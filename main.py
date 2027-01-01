"""The web API.

    uv run fastapi dev main.py

Then open http://127.0.0.1:8000/docs
"""
from contextlib import asynccontextmanager
from datetime import date
from pathlib import Path
from typing import Annotated, Literal

import psycopg
from fastapi import Depends, FastAPI, HTTPException, Query, Request, Response
from fastapi.responses import JSONResponse
from psycopg_pool import ConnectionPool
from pydantic import BaseModel

from database import DATABASE_URL
from model import embed_query, rerank_scores
from search import find_similar, has_embeddings


@asynccontextmanager
async def lifespan(app):
    """Load the AI models, so the first search isn't slow. Then open a few
    database connections and share them."""
    embed_query("house")
    rerank_scores("house", ["house"])
    # The free online database sleeps when nobody uses it, so give it time to wake.
    with ConnectionPool(DATABASE_URL, min_size=1, max_size=5, timeout=20,
                        check=ConnectionPool.check_connection) as pool:
        app.state.pool = pool
        yield


app = FastAPI(title="Planning precedent finder", lifespan=lifespan)


def get_conn(request: Request):
    """Lend one connection to a request, then take it back."""
    with request.app.state.pool.connection() as conn:
        yield conn


@app.exception_handler(psycopg.OperationalError)
def database_down(request, exc):
    detail = ("The database isn't running. Start it with: docker compose up -d"
              if "@localhost" in DATABASE_URL else
              "The database isn't answering. Please try again in a minute.")
    return JSONResponse({"detail": detail}, status_code=503)


class SecondTry(BaseModel):
    """A later application at the same spot that was granted."""
    app_number: str
    description: str
    received_date: date | None
    decision_date: date | None
    source_url: str | None


class Reason(BaseModel):
    # council: why the council refused it. final: why the appeal refused it.
    # change: what the appeal said must change. allowed: why the appeal said yes.
    source: Literal["council", "final", "change", "allowed"]
    reason: str
    topics: list[str]


class Appeal(BaseModel):
    """What the official appeal papers say about a case."""
    case_number: str
    scanned: bool  # read from a picture, so it may have small mistakes
    new_plans: bool
    order_url: str | None
    report_url: str | None
    reasons: list[Reason]


class Case(BaseModel):
    id: int
    authority: str
    app_number: str
    outcome: Literal["granted", "refused", "split"]
    description: str
    address: str | None
    received_date: date | None
    days_to_decision: int | None
    distance_m: int
    lat: float
    lng: float
    source_url: str | None
    score: float | None  # from the re-ranker, in best mode only
    close: bool
    second_try: SecondTry | None
    appeal: Appeal | None


class SearchResult(BaseModel):
    mode: Literal["words", "meaning", "both", "best"]
    show: Literal["all", "refused", "second_try", "reasons"]
    total: int
    granted: int
    refused: int
    split: int  # part granted, part refused
    median_days: int | None
    cases: list[Case]


@app.get("/precedents")
def precedents(
    conn: Annotated[psycopg.Connection, Depends(get_conn)],
    response: Response,
    text: Annotated[str, Query(min_length=3, max_length=200)],
    lat: Annotated[float, Query(ge=51, le=56)],
    lng: Annotated[float, Query(ge=-11, le=-5)],
    km: Annotated[float, Query(gt=0, le=20)] = 2,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    mode: Literal["words", "meaning", "both", "best"] = "best",
    show: Literal["all", "refused", "second_try", "reasons"] = "all",
) -> SearchResult:
    """Decided applications near a point that match the text, best match first."""
    if mode != "words" and not has_embeddings(conn):
        raise HTTPException(503, "Search by meaning isn't set up yet. Run: uv run embed.py")
    # Vercel can reuse the answer to the same search for a day. Browsers can't.
    response.headers["Cache-Control"] = "public, max-age=0, s-maxage=86400"
    return find_similar(conn, text, lat, lng, km, limit, mode, show)


# The built page. While developing, Vite serves it instead.
PAGE = Path(__file__).parent / "web/dist"
if PAGE.exists():
    app.frontend("/", directory=PAGE)
