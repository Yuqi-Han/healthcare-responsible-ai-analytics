"""Read-only GET endpoints for the local snapshot."""

import sqlite3
from contextlib import closing
from fastapi import FastAPI, HTTPException
from pipeline import DB

app = FastAPI(title="Cost Risk Lab", version="2.0")


def query(sql, args=()):
    with closing(sqlite3.connect(DB.as_uri() + "?mode=ro", uri=True)) as db:
        db.row_factory = sqlite3.Row
        return [dict(r) for r in db.execute(sql, args)]


@app.get("/reports/{name}")
def reports(name: str):
    if (
        name
        not in "models cohorts tuning checks actions drift inventory tickets verdict topk monthly retests importance subgroups loss calibration capacity".split()
    ):
        raise HTTPException(404)
    return query(f'select * from "{name}"')


@app.get("/cases/{member}")
def detail(member: str):
    rows = query("select * from cases where member=?", (member,))
    if not rows:
        raise HTTPException(404)
    return {
        "case": rows[0],
        "evidence": query("select * from explanations where member=?", (member,)),
    }
