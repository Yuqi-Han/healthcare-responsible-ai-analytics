"""Check independent engines against source totals, plus API and longitudinal replay."""

from api import app, query
from pipeline import DB, SQL
from cohort import generate
from fastapi.testclient import TestClient
import duckdb, os, sys

if __name__ == "__main__":
    client = TestClient(app)
    for (
        name
    ) in "models cohorts tuning checks actions drift importance subgroups loss calibration capacity".split():
        assert client.get("/reports/" + name).json() == query("select * from " + name)
    assert client.get("/reports/secrets").status_code == 404
    assert client.post("/reports/models").status_code == 405
    for r in query("select distinct member from explanations"):
        assert len(client.get("/cases/" + r["member"]).json()["evidence"]) == 10
    warehouse = duckdb.connect()
    dest = DB.with_name("monthly.parquet")
    dest.unlink(missing_ok=True)
    _, rows, _ = generate(keep=True)
    warehouse.execute(
        "create table ledger(member varchar, period varchar, paid integer, visits integer,ed integer,ip integer,rx integer)"
    )
    for i in range(0, len(rows), 20000):
        warehouse.execute(
            "insert into ledger select unnest(?),unnest(?),unnest(?),unnest(?),unnest(?),unnest(?),unnest(?)",
            list(map(list, zip(*(r.values() for r in rows[i : i + 20000])))),
        )
    warehouse.table("ledger").write_parquet(str(dest))
    assert warehouse.execute(
        "select member,sum(paid) from read_parquet(?) where substr(member,2,4)=substr(period,1,4) and substr(member,2,4)>='2024' group by member order by member",
        [str(dest)],
    ).fetchall() == [
        tuple(r.values())
        for r in query("select member,future_cost from cases order by member")
    ]
    if "--postgres" in sys.argv:
        import psycopg

        with psycopg.connect(os.environ["CATALOG_DSN"]) as pg:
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
    print("Replicas verified")
