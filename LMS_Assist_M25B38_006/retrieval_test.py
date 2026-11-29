"""Offline test (no API): how many required clauses does the retriever find?"""
import csv
from data import ROOT
from evalset import ALL, CASES
from tools import retrieve


def run():
    rows = []
    for case, _, needed in CASES:
        row = {"case": case, "needed": needed}
        for v in ("v1", "v2"):
            got = retrieve(ALL[case], version=v)
            row[f"{v}_found"] = sum(c in got for c in needed.split())
            row[f"{v}_clauses"] = " ".join(got)
        row["total_needed"] = len(needed.split())
        rows.append(row)
    (ROOT / "results").mkdir(exist_ok=True)
    with open(ROOT / "results" / "retrieval_test.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=rows[0])
        w.writeheader()
        w.writerows(rows)
    return {v: sum(r[f"{v}_found"] for r in rows) for v in ("v1", "v2")}, sum(r["total_needed"] for r in rows)


if __name__ == "__main__":
    print(run())
