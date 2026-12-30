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

# Close matches

On 30 December 2026 Claude judged the rest of the top 30 for each search (340 more),
shuffled and without seeing their scores. Only 38% of all 30 were useful, so showing
all of them as "similar" was misleading.

Two re-rankers were tried on the same results:

| Re-ranker | Useful in top 5 | Useful in top 10 |
|---|---|---|
| ms-marco-MiniLM-L-6-v2 | 3.5 | 6.5 |
| jina-reranker-v1-turbo-en | 3.5 | 6.3 |

MiniLM also separated useful from weak cases better, so the search uses it. It reads
only the first 600 characters of a description, which was about three times faster and
gave 6.4 in the top 10.

A score of -4.0 or more counts as a close match. A higher limit left some searches
with nothing. A lower one let in more weak cases.

# Council words

"Granny flat" was missing cases that the council calls a "family flat". The search now
also tries the council's wording for a few phrases (`wording.py`). That changed six of
the 20 searches. Claude also judged the 91 new cases that came up while trying this,
knowing they were new.

| All 20 searches | Before | After |
|---|---|---|
| Useful in top 10 | 6.4 | 6.7 |
| Close matches shown | 14.0 | 16.6 |
| Useful close matches | 66% | 67% |

The limit and the word list were chosen using these same 20 searches, so expect new
searches to do a little worse. Weak spots: "side extension over garage" (6 of 28 close
matches useful) and "new house in the back garden" (3 of 13).
