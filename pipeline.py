from evaluate import study
from cohort import ROOT
from pathlib import Path
import sqlite3, json, csv, xlsxwriter
from contextlib import closing

SITE = ROOT / "docs"
DB = ROOT / "work" / "risk.db"
SQL = (ROOT / "sql/reconcile.sql").read_text()


def save(db, data):
    for table, rows in data.items():
        if not rows:
            continue
        columns = ",".join(
            '"'
            + k
            + '" '
            + ("INTEGER" if type(v) == int else "REAL" if type(v) == float else "TEXT")
            for k, v in rows[0].items()
        )
        db.execute(f'create table "{table}" ({columns})')
        db.executemany(
            f'insert into "{table}" values (' + ",".join("?" for _ in rows[0]) + ")",
            [tuple(r.values()) for r in rows],
        )
    db.execute("CREATE UNIQUE INDEX member_lookup ON cases(member)")
    db.execute("CREATE INDEX case_outcome ON cases(split,outcome)")
    assert (
        db.execute((ROOT / "sql/validation.sql").read_text()).fetchall()
        == db.execute(
            "select split,members,selected,events,fp,fn from models where model='Calibrated' order by split"
        ).fetchall()
    )
    assert (
        db.execute(
            "select split,sum(events),sum(flagged),sum(missed),sum(paid_usd) from bi group by split order by split"
        ).fetchall()
        == db.execute(
            "select split,sum(actual),sum(flag),sum(actual*(1-flag)),sum(future_cost) from cases group by split order by split"
        ).fetchall()
    )
    assert (
        db.execute((ROOT / "sql/queue.sql").read_text()).fetchall()
        == db.execute(
            "select split,sum(top_k*event),sum((1-top_k)*locked*event) from queue where split!='Repaired' group by split order by split"
        ).fetchall()
    )
    cursor = db.execute(SQL)
    data["reconciliation"] = [
        dict(zip([d[0] for d in cursor.description], r)) for r in cursor
    ]
    db.commit()


def render(data, path):
    path.mkdir(exist_ok=True)
    with xlsxwriter.Workbook(
        path / "risk.xlsx", {"strings_to_formulas": False, "strings_to_urls": False}
    ) as book:
        fmt = book.add_format(
            {
                "bold": True,
                "font_size": 14,
                "font_color": "white",
                "bg_color": "#163552",
                "valign": "vcenter",
            }
        )
        idx = book.add_worksheet("Index")
        idx.set_column(0, 1, 28)
        idx.write_row(0, 0, ["Cost Risk Lab", "Rows"], fmt)
        for i, (k, rows) in enumerate(data.items(), 1):
            with (path / (k + ".csv")).open("w", encoding="utf8", newline="") as f:
                if not rows:
                    f.write("status\n")
                    continue
                writer = csv.DictWriter(
                    f, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(rows)
            if not rows:
                idx.write(i, 0, k)
                idx.write(i, 1, 0)
                s = book.add_worksheet(k)
                s.write(0, 0, "No findings")
                continue
            idx.write_url(i, 0, "internal:" + k + "!A1", string=k)
            idx.write(i, 1, len(rows))
            s = book.add_worksheet(k)
            s.merge_range(
                0, 0, 0, len(rows[0]) - 1, "SYNTHETIC    /    " + k.upper(), fmt
            )
            s.set_row(0, 32)
            s.freeze_panes(3, 1)
            s.add_table(
                2,
                0,
                len(rows) + 2,
                len(rows[0]) - 1,
                {
                    "columns": [{"header": a} for a in rows[0]],
                    "style": "Table Style Medium 2",
                },
            )
            for j, a in enumerate(rows[0]):
                s.set_column(
                    j, j, max([18, len(a) + 3] + [len(str(r[a])) + 2 for r in rows])
                )
            for j, r in enumerate(rows, 3):
                s.write_row(j, 0, list(r.values()))
    text = (
        (ROOT / "template.html")
        .read_text(encoding="utf8")
        .replace(
            "__DATA__", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
        )
    )
    (path / "index.html").write_bytes(text.encode())


def build():
    data = study()
    DB.parent.mkdir(exist_ok=True)
    new = DB.with_suffix(".new")
    new.unlink(missing_ok=True)
    with closing(sqlite3.connect(new)) as db:
        save(db, data)
    render(data, SITE)
    new.replace(DB)
    print(len(data), data["checks"])


if __name__ == "__main__":
    build()
