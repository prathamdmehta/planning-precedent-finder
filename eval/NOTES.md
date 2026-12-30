# How these labels were made

Claude (an AI model) judged all 251 search results on 28 December 2026, not a person.
Results from both search modes were pooled and shuffled, and the mode was hidden.

Rule: "y" if the work searched for is a real part of the application, "n" if it is a
different kind of work or only a passing mention. About 35 cases were borderline.

Nine more cases were judged later the same day, when the "both" mode was added. Those
were not blind: they could only have come from "both".

# How "Second try" pairs were checked

On 30 December 2026, Claude read 60 randomly chosen pairs from all councils and judged
59 to be the same project trying again. The other was unclear. The same limits are used
in `second_tries.py`. In about a quarter of all pairs the wording barely changed.
