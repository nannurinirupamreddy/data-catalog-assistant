"""Score the catalog tools against the BM25 baseline.

Two numbers per method and split:
  answer accuracy        the top result is the right table, field, rule, or mapping row
  citation correctness   the citation points at that exact item (for example the field, not just its table)
                         and resolves to a real location in the source files

Run:  python eval/run_eval.py
"""
import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from dca.catalog import Baseline, Catalog  # noqa: E402

HERE = Path(__file__).resolve().parent


def answer_ok(expected: str, got: str) -> bool:
    if got == expected:
        return True
    # A chunk-level answer counts as right if it is the table that contains the expected field.
    return expected.startswith("field:") and got == "table:" + expected[6:].split(".")[0]


def score(method, catalog, questions):
    a = c = 0
    misses = []
    for item in questions:
        ans = method.ask(item["q"])
        top = ans.ids[0] if ans.ids else ""
        exp_cit = catalog.by_id[item["expected"]].citation
        ok_a = answer_ok(item["expected"], top)
        ok_c = bool(ans.citations) and ans.citations[0] == exp_cit and catalog.resolve(ans.citations[0])
        a += ok_a
        c += ok_c
        if not ok_c:
            misses.append((item["q"], item["expected"], top))
    n = len(questions)
    return a / n, c / n, misses


def main():
    catalog = Catalog()
    questions = json.loads((HERE / "questions.json").read_text())
    methods = {"baseline (BM25 over chunks)": Baseline(catalog), "tools (routing + exact match)": catalog}
    print(f"{'method':32s} {'split':5s} {'n':>3s} {'answer acc':>11s} {'citation':>9s}")
    report = {}
    for name, m in methods.items():
        for split in ("dev", "test"):
            qs = [q for q in questions if q["split"] == split]
            acc, cit, misses = score(m, catalog, qs)
            report[(name, split)] = misses
            print(f"{name:32s} {split:5s} {len(qs):3d} {acc:10.1%} {cit:9.1%}")
    if "-v" in sys.argv:
        for (name, split), misses in report.items():
            for q, exp, got in misses:
                print(f"  MISS [{name} / {split}] {q!r}: expected {exp}, got {got}")


if __name__ == "__main__":
    main()
