"""Check independent engines against source totals, plus API and longitudinal replay."""

from api import app, query
from pipeline import DB, SQL
from cohort import generate
from pathlib import Path
import asyncio, csv, faulthandler, os, sys, tempfile
import httpx


async def verify_routes():
    reports = "models cohorts tuning checks actions drift inventory tickets verdict topk monthly retests importance subgroups loss calibration capacity"
    async with httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app), base_url="http://test"
    ) as client:
        for name in reports.split():
            response = await client.get("/reports/" + name)
            assert response.json() == query("select * from " + name)
        assert (await client.get("/reports/secrets")).status_code == 404
        assert (await client.post("/reports/models")).status_code == 405
        for r in query("select distinct member from explanations"):
            response = await client.get("/cases/" + r["member"])
            assert len(response.json()["evidence"]) == 10


if __name__ == "__main__":
    faulthandler.dump_traceback_later(120, exit=True)
    asyncio.run(verify_routes())
    print("Read-only API verified", flush=True)
    import duckdb

    warehouse = duckdb.connect(config={"threads": 2})
    dest = DB.with_name("monthly.parquet")
    dest.unlink(missing_ok=True)
    _, rows, _ = generate(keep=True)
    assert len(rows) == 360000
    with tempfile.TemporaryDirectory() as tmp:
        path = Path(tmp) / "ledger.csv"
        with path.open("w", newline="") as f:
            writer = csv.writer(f)
            writer.writerow(["member", "period", "paid", "visits", "ed", "ip", "rx"])
            writer.writerows(r.values() for r in rows)
        del rows
        print("Monthly ledger generated", flush=True)
        warehouse.read_csv(
            str(path),
            header=True,
            dtype=[
                "VARCHAR",
                "VARCHAR",
                "INTEGER",
                "INTEGER",
                "INTEGER",
                "INTEGER",
                "INTEGER",
            ],
        ).write_parquet(str(dest))
    assert warehouse.execute(
        "select count(*) from read_parquet(?)", [str(dest)]
    ).fetchone() == (360000,)
    assert warehouse.execute(
        "select member,sum(paid) from read_parquet(?) where substr(member,2,4)=substr(period,1,4) and substr(member,2,4)>='2024' group by member order by member",
        [str(dest)],
    ).fetchall() == [
        tuple(r.values())
        for r in query("select member,future_cost from cases order by member")
    ]
    warehouse.close()
    print("Parquet totals verified", flush=True)
    if "--postgres" in sys.argv:
        import psycopg

        with psycopg.connect(
            os.environ["CATALOG_DSN"],
            connect_timeout=12,
            options="-c statement_timeout=20000",
        ) as pg:
            records = query("select * from cases")
            cols = ",".join(
                '"'
                + k
                + '" '
                + {int: "integer", float: "double precision", str: "text"}[type(v)]
                for k, v in records[0].items()
            )
            pg.execute(f"create temp table cases({cols})")
            with pg.cursor().copy("copy cases from stdin") as c:
                for r in records:
                    c.write_row(tuple(r.values()))
            assert pg.execute(SQL).fetchall() == [tuple(r.values()) for r in query(SQL)]
    faulthandler.cancel_dump_traceback_later()
    print("Replicas verified")
