"""Pull the reasons for a refusal out of the appeal papers.

    council_reasons(report)   the council's reasons, given in the inspector's report
    order_reasons(order)      the final reasons, from the signed order
    order_outcome(order)      granted, refused or split, from the signed order
    design_changes(order)     what a granted order said must change in the design
    topics(reason)            what a reason is about, in plain words

The first two return a list with the wording of each reason, or an empty list if the
paper doesn't give them clearly. A missing reason is better than a wrong one.
"""
import re

# Lines printed on every page, which would otherwise land in the middle of a reason.
PAGE_LINE = re.compile(
    r"^.*(\bPage \d+ of \d+|Inspector.?s Report\s*$).*$", re.MULTILINE | re.IGNORECASE)

DECISION = re.compile(r"^\s*\d+\.0?\.?\s+Planning Authority(?:.?s)? Decision\b(?!.*\.{4}).*$",
                      re.MULTILINE | re.IGNORECASE)
# Some reports only have the smaller heading. It must be followed by a refusal.
SMALL_DECISION = re.compile(
    r"^\W*(?:\d+\.\d+\.?\s*)?Decision\s*$(?=[\s\S]{0,250}\brefus)", re.MULTILINE)
# What follows the reasons in a report. These are headings, so capitals matter:
# a reason can have a line that starts with "planning history within the area".
AFTER_DECISION = re.compile(
    r"^\s*(?:\d+\.\d+(?:\.\d+)*\.?\s+|\d+\.0\s+)?"
    r"(?:(?:Planning Authority|Technical|Internal|Other Technical|Planner.?s|Planning(?: Officer.?s)?)"
    r" Reports?\b(?! (?:is|was|states|notes|dated|indicat))"
    r"|Planning History|Prescribed Bodies|Third[- ]Party (?:Observations|Submissions)"
    r"|Decision Date)|^\s*\d+\.2\.?(?:0|1)?\.?\s+[A-Z][^\n]{0,60}$", re.MULTILINE)

# A scan can garble the last word of this heading.
ORDER_REASONS = re.compile(r"^\s*Reasons? and (?:Considerations?.*|\w+\s*)$", re.MULTILINE | re.IGNORECASE)
# The signature, or the part about where it disagrees with the inspector.
AFTER_ORDER = re.compile(
    r"duly au|^\s*Member of An\b|Member of An Bord|Planning Commissioner|the seal of the|Dated this"
    r"|^\s*Conditions\s*$|^\s*In (?:deciding not to|not) accept", re.MULTILINE | re.IGNORECASE)

# When the reasons aren't numbered, they start after words like these.
INTRO = re.compile(
    r"(?:following|stated|below|summari[sz]ed|outlined)[^.:;,]{0,60}reasons?[^.:;,]{0,40}[:;.,\-–…]+\s"
    r"|\bas follows\W+"
    r"|\breasons?(?: for refusal)?(?: were)?\s*[:…][\-–]*\s|\breasons for refusal were\s"
    r"|\breasons?,?\s+(?:which|that)\s+(?:states?d?|are|were|notes|refers\s+to)(?:\s+that)?\s"
    r"|\breasons?\s+(?:was|were)\s+stated(?:\s+which\s+refers\s+to\s|\.\s)|\breasons?\.\s"
    r"|\breasons (?=relating to)|\bbecause\s|\bon the\s+grounds\s+(?:that|of)\s"
    r"|\brefused?\b[^.]{0,60}\bdue to\s", re.IGNORECASE)
NUMBER_WORDS = ["one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten"]
AREA = re.compile(r"development of the (?:area|aera|County)s?\b", re.IGNORECASE)


def tidy(text):
    text = re.sub(r"\s+", " ", text).strip()
    return text.lstrip(" -–•:)‘’“”'\"").rstrip(" -–•:‘’“”'\"")


def drop_signature(text):
    """Cut the signer's name, or the scribble a scanner made of the signature."""
    ends = [match.end() for match in AREA.finditer(text)]
    if not ends or len(text) - ends[-1] > 120:
        ends = [match.end() - 1 for match in re.finditer(r"[a-z)\d]\.(?=\s|$)", text)]
    return text[:ends[-1]] + "." if ends and len(text) - ends[-1] <= 120 else text


def cut_run_on(text):
    """If a lot follows the usual last words of a reason, it has run into the next
    part of the report."""
    end = AREA.search(text)
    return text[:end.end()] + "." if end and len(text) - end.end() > 1500 else text


def split_numbered(text, most=10):
    """Return (text before "1.", [item 1, item 2, ...]).

    Only 1, 2, 3 in order counts, so "Section 2." or a table number isn't taken
    for a new reason.
    """
    starts, position = [], 0
    for number in range(1, most + 1):
        word = NUMBER_WORDS[number - 1] if number <= len(NUMBER_WORDS) else number
        marker = re.compile(
            rf"^[ \t]*[“‘\"']?(?:\(?{number}[.):](?!\d)|{number}(?=[ \t]+[A-Z][a-z])"
            rf"|Reason (?:No\.? ?)?(?:{number}|{word})\b[:.]?|R{number}\b[:.]?)[ \t]*",
            re.MULTILINE | re.IGNORECASE)
        match = marker.search(text, position)
        if not match:
            break
        starts.append(match)
        position = match.end()
    if not starts:
        return text, []
    ends = [match.start() for match in starts[1:]] + [len(text)]
    return text[:starts[0].start()], [text[m.end():end] for m, end in zip(starts, ends)]


def clean_page_lines(text):
    return PAGE_LINE.sub("", text.replace("\u00a0", " "))


def stated_count(text):
    """How many reasons the report says there are: "for 4 no. reasons" is 4."""
    match = re.search(rf"\b({'|'.join(NUMBER_WORDS)}|\d)\s*(?:no\.?|number)?\s*(?:stated\s+)?reasons?\b",
                      text[:600], re.IGNORECASE)
    if match:
        word = match[1].lower()
        return NUMBER_WORDS.index(word) + 1 if word in NUMBER_WORDS else int(word)


def split_marked(text):
    """Reasons marked by bullets, (i) (ii), or "The first reason". A bullet can also
    be a list inside one reason, so the number of parts must match what the report says,
    or every part must end like a full reason."""
    count = stated_count(text)
    for marker in (r"^[ \t]*•[ \t]*", r"(?:^[ \t]*|\s)\(?[ivx]{1,4}\)\s", r"\bThe (?=\w+ reason\b)"):
        items = re.split(marker, text, flags=re.MULTILINE)[1:]
        if len(items) > 1 and (len(items) == count or all(AREA.search(item) for item in items)):
            return items
    return []


def council_reasons(report):
    text = clean_page_lines(report)
    headings = list(DECISION.finditer(text)) or list(SMALL_DECISION.finditer(text))[:1]
    if not headings:
        return []
    number = re.search(r"\d+", headings[-1].group())
    section = number[0] if number else r"\d+"
    text = text[headings[-1].end():]
    # The first heading after "Decision" itself.
    text = re.sub(r"^\s*(?:\d+\.1\.?(?:0|1)?\.?\s*)?(?:Planning Authority )?Decision\s*$", "",
                  text, count=1, flags=re.MULTILINE | re.IGNORECASE)
    end = AFTER_DECISION.search(text)
    text = text[:end.start()] if end else text[:6000]
    if not re.search(r"refus", text, re.IGNORECASE):
        return []
    text = re.sub(rf"^\s*{section}\.1\.\d+\.?\s", "", text, flags=re.MULTILINE)  # 3.1.1.
    before, items = split_numbered(text)
    items = items or split_marked(before)
    if not items:
        intro = INTRO.search(before)
        items = [before[intro.end():]] if intro else []
    items = [re.sub(r"^\w+ reason (?:for refusal )?(?:stated? that|refers to) ", "", tidy(item))
             for item in items]
    return [cut_run_on(item) for item in items if len(item) > 40]


def order_reasons(order):
    text = clean_page_lines(order)
    headings = list(ORDER_REASONS.finditer(text))
    if not headings:
        return []
    text = text[headings[-1].end():]
    end = AFTER_ORDER.search(text)
    if not end:
        return []
    before, items = split_numbered(text[:end.start()])
    # An unnumbered order has one reason, sometimes in several paragraphs.
    items = [drop_signature(tidy(item)) for item in items or [before]]
    return [cut_run_on(item) for item in items if len(item) > 40]


def order_outcome(order):
    """None if the order only changed conditions, or can't be read."""
    words = {word.lower() for word in re.findall(r"^\W*(REFUSE|GRANT)\b", order, re.MULTILINE)}
    if len(words) == 2:
        return "split"
    return {"refuse": "refused", "grant": "granted"}[words.pop()] if words else None


CONDITIONS = re.compile(r"^\s*Conditions?\W*$", re.MULTILINE | re.IGNORECASE)
CHANGE = re.compile(
    r"development shall be (?:amended|modified|revised)|design shall be (?:amended|modified|revised)"
    r"|shall be (?:amended|modified|revised) (?:as follows|to )"
    r"|shall be (?:omitted|lowered|relocated|reduced|set back)|\bthe omission of\b"
    r"|(?:opaque|obscured?|frosted)[- ](?:glaz|glass)", re.IGNORECASE)
# Nearly every permission has conditions like these. They don't change the design.
ROUTINE = re.compile(
    r"landscap|planting|\bcables\b|decommission|construction (?:management|traffic|hours)"
    r"|bond\b|financial contribution|drainage|noise", re.IGNORECASE)


def design_changes(order):
    """The conditions that made the owner change the design, such as "the attic
    windows shall be fitted with opaque glazing", in the order's own words."""
    text = clean_page_lines(order)
    headings = list(CONDITIONS.finditer(text))
    if not headings:
        return []
    text = text[headings[-1].end():]
    end = AFTER_ORDER.search(text)
    _, items = split_numbered(text[:end.start()] if end else text, most=60)
    items = [drop_signature(tidy(item)) for item in items]
    return [item for item in items
            if CHANGE.search(item) and not ROUTINE.search(item) and len(item) <= 1500]


def is_about(app_number, *papers):
    """Do the papers give this council file number? Councils and orders punctuate
    it differently ("21/1193" and "211193"), so only letters and digits count."""
    def plain(text):
        return re.sub(r"[\W_]", "", text).upper()

    refs = re.findall(r"(?:Register\W+Reference\W+N\w+|Reg\.?\s*Ref\.?(?:\s*No\.?)?)\s*:?\s*([^\n]+)",
                      "\n".join(papers), re.IGNORECASE)
    return any(plain(app_number) in plain(ref) for ref in refs)


# What the page calls each topic, and the words that show a reason is about it.
TOPICS = {
    "Overlooking or privacy": r"overlook|privacy",
    "Overshadowing or light": r"overshadow|daylight|sunlight|loss of light",
    "Too big or too close": r"overbearing|over-? ?development|over-? ?dominan|massing|\bbulk\b"
                            r"|excessive (?:in )?(?:scale|height|size)"
                            r"|(?:size|height|scale),? (?:and )?(?:size|bulk|height|mass|scale)\b"
                            r"|proximity (?:to|of) (?:the )?(?:site |shared )?boundar|cramped"
                            r"|backland|separation distance",
    "Design or look": r"visually|visual (?:amenit|impact)|incongruous|obtrusive|out of character"
                      r"|character of the (?:area|street|surrounding|existing)|streetscape"
                      r"|architectural (?:quality|expression|treatment|detailing)|design quality|pastiche"
                      r"|design response|rural design|siting and design of|urban in character",
    "Road safety or access": r"traffic (?:hazard|safety|movement|congestion)|sight ?-?lines?|sight distance"
                             r"|road safety|public safety|pedestrian safety|car parking|vehicular access"
                             r"|new access|pedestrian and cycle|cycle permeability",
    "Waste water or drainage": r"waste ?-?water|effluent|percolation|septic|surface water|drainage|sewer"
                               r"|water pollution|groundwater|on-?site treatment",
    "Flooding": r"\bflood",
    "Rural housing rules": r"local need|housing need|rural housing|rural[- ]generated"
                           r"|(?:need to|economic or social need) (?:live|reside)|one-off hous",
    "Too much building in the countryside": r"ribbon|suburbani[sz]ation|haphazard|piecemeal|random (?:rural|development)"
                                            r"|urban sprawl|linear sprawl|absorb further|rural housing densit"
                                            r"|excessive (?:density|concentration) of (?:development|housing)",
    # Many reasons mention the zoning in passing, so look for a clash with it.
    "Zoning": r"not (?:a )?permi(?:tted|ssible)[^.]{0,60}(?:\bzon|matrix)"
              r"|(?:\bzon|matrix)[^.]{0,120}not permi(?:tted|ssible)"
              r"|contrav[^.]{0,80}\bzon|contrary to[^.]{0,60}\bzoning|\bzoning[^.]{0,40}contrav",
    "Heritage": r"protected structure|architectural (?:conservation|heritage)|\bheritage\b|archaeolog",
    "Open space or room standards":
        r"(?:quality|quantum|quantity|provi|lack|absence|adequate|insufficient|minimum|standard)[^.]{0,80}"
        r"(?:open|amenity) space|(?:open|amenity) space[^.]{0,40}(?:design|requirement|standard|useab|provision)"
        r"|storage (?:space|provision|area)|floor area|minimum standards"
        r"|(?:amenity|amenities) (?:of|for) (?:the )?(?:future|prospective)|future (?:residents|occupants|occupiers)",
    "Too close to a road or power line": r"building line|set ?-?back|overhead line",
    "Noise": r"\bnoise\b",
    "Nature": r"hedgerow|biodiversity|\bhabitat|european sites?|natura 2000|appropriate assessment"
              r"|\btrees?\b|landscape (?:character|sensitivity)",
    "Not enough proof or detail":
        r"(?:insufficient|inadequate|lack of|absence of)(?: \w+){0,3} (?:information|detail|detailing|evidence)"
        r"|not (?:\w+ )?(?:demonstrated|satisfied)|not (?:\w+ )?been (?:demonstrated|submitted|provided)"
        r"|fail(?:ed|s) to (?:demonstrate|establish)",
    "Unauthorised work": r"unauthori[sz]ed",
}
TOPICS = {name: re.compile(words, re.IGNORECASE) for name, words in TOPICS.items()}


# "the modified development, as submitted with the first party grounds of appeal"
NEW_PLANS = re.compile(
    r"\b(?:modified|revised|amended|alternative)\b[^.]{0,80}\b(?:submitted|lodged|received)\b"
    r"[^.]{0,60}\b(?:appeal|Board|Bord|Commission)", re.IGNORECASE)


def topics(reason):
    return [name for name, words in TOPICS.items() if words.search(reason)]
