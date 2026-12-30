# Planning precedent finder

**Before you spend money on plans, see what happened when people near you asked to build something similar.**

Describe the work in your own words, such as "turn garage into a room", and pick a place in Ireland. You get the most similar past planning applications nearby, whether each was granted or refused, and how long the council took.

![A search for a granny flat within 5 km of Naas. Ten of 15 close matches were granted. They are listed beside a map.](docs/screenshot.jpg)

It covers about 285,000 decided applications from all 31 councils since 2016.

## What makes it different

- **Search by meaning.** Councils write "conversion of existing domestic garage to habitable accommodation". You can type "turn garage into a room" and still find it.
- **Second try.** Pick a refused case that was granted later at the same spot, and see both versions side by side with the changes highlighted.
- **Measured, not just claimed.** The search is tested, and the test is in this repo.

## Does the search work?

I compared four ways of searching, using 20 everyday searches in Kildare. The score is the average number of useful cases in the top 10.

| Search | Useful in top 10 |
|---|---|
| Exact words | 3.8 |
| Meaning | 5.5 |
| Both combined | 5.9 |
| **Both, then re-ranked** (what the page uses) | **6.7** |

Exact words found nothing at all for 6 of the 20 searches. On the page, 67% of the cases counted as close matches were useful, compared with 38% of the 30 cases it used to count.

It is a small test, and an AI model judged the results, not a person. I also tuned the search on these 20 searches, so new ones may do a little worse. The method and its limits are in [`eval/NOTES.md`](eval/NOTES.md). To repeat it: `uv run evaluate.py score`.

## How it works

```
Government API -> fetch_planning.py -> CSV -> load.py -> PostgreSQL -> FastAPI -> React
                                                 |            |
                                        cleaning.py      embed.py (meaning)
                                                         second_tries.py
```

- **Cleaning.** Councils use over 150 decision labels ("GRNT AND REF PER.,GRANT AND REF. RETENT"). `cleaning.py` turns them into a few shared ones and removes applicants' names.
- **Appeals.** The outcome shown is the final one. An appeal can overturn the council.
- **Search.** PostgreSQL full-text search and [pgvector](https://github.com/pgvector/pgvector) embeddings each rank the cases inside a PostGIS radius. The two rankings are merged with reciprocal rank fusion.
- **Council words.** You say "granny flat" and councils write "family flat". `wording.py` holds a short list of these, and the search tries both.
- **Close matches.** A re-ranking model reads your search next to each of the best cases and scores the match. Only good scores are counted. The rest are listed under "Less similar cases".
- **Second try.** The data doesn't link a refusal to a later application, so `second_tries.py` matches them by place, time, address and wording.

| Part | Built with |
|---|---|
| Database | PostgreSQL 16, PostGIS, pgvector |
| API | Python, FastAPI, psycopg |
| Page | React, Vite, Leaflet |
| AI | `BAAI/bge-small-en-v1.5` and `ms-marco-MiniLM-L-6-v2`, run locally with fastembed |

## Run it

You need [Docker](https://www.docker.com/), [uv](https://docs.astral.sh/uv/) and Node 22.12 or newer.

```bash
docker compose up -d --build           # database
uv run fetch_planning.py Kildare       # one council; see the file for more
uv run load.py
uv run embed.py                        # minutes for one council, hours for all
uv run fastapi dev main.py             # http://127.0.0.1:8000/docs

cd web
npm install
npm run dev                            # http://localhost:5173
```

Run the tests with `uv run pytest`.

## Limits

- **It is not a prediction.** It shows what happened before, not your chance of approval, and withdrawn or incomplete applications are not counted.
- **It doesn't know why** a case was refused. The council file does.
- "Second try" pairs are matched by rules and can be wrong. Sometimes the wording is identical, because the change was in the drawings.
- Dún Laoghaire-Rathdown and Wexford publish only the first 80 characters of each description.
- Some councils' data is behind. In December 2026, Cork City's ended in November 2025 and Dublin City's in July 2026.
- Name removal catches common patterns, not every case.

This is a student project. It is not official, and it is not planning advice.

## Data and licence

Planning data: National Planning Applications, Department of Housing, Local Government and Heritage, from [data.gov.ie](https://data.gov.ie/dataset/national-planning-applications), licensed [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Labels were simplified and names removed. Map: © OpenStreetMap contributors.

The code is under the [MIT licence](LICENSE). It was built with help from Claude, an AI model.
