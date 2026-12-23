"""对比原始方案与结构复核。checks.tsv 为独立编写的功能用例，不含用户调研。"""
from csv import DictReader
from linker import link, interpret, load_model
from experiment import OUT, dump, write_rows, samples, ROOT


def evaluate(rows, model):
    out = []
    for row in rows:
        expected = (row["start"], row["end"])
        rec = {k:row[k] for k in ("query","start","end")}
        rec["kind"] = row.get("type", row.get("kind"))
        for key, fn in (("base", link), ("review", interpret)):
            try:
                d = fn(row["query"], model)
                a,b = d["from"]["name"], d["to"]["name"]
                rec[key + "_pair"] = a + " → " + b if d["accepted"] else ""
                rec[key] = ("right" if (a,b) == expected else "wrong") if d["accepted"] else "defer"
            except ValueError:
                rec[key], rec[key + "_pair"] = "defer", ""
        out.append(rec)
    return out


def summarize(rows, detailed=True):
    ans = {}
    for kind in ["all"] + (sorted({r["kind"] for r in rows}) if detailed else []):
        part = [r for r in rows if r["kind"] == kind or kind == "all"]
        group = {"n":len(part)}
        for key in ("base", "review"):
            group[key] = {x:sum(r[key] == x for r in part) for x in ("right", "wrong", "defer")}
        ans[kind] = group
    return ans


def main():
    model = load_model()
    with open(ROOT / "data/checks.tsv", encoding="utf8") as f:
        checks = evaluate(list(DictReader(f, delimiter="\t")), model)
    main_rows = evaluate([r for r in samples() if r["split"] == "test"], model)
    write_rows(OUT/"checks.csv", checks)
    write_rows(OUT/"review.csv", main_rows)
    report = {"heldout": summarize(main_rows), "cases":summarize(checks)}
    dump(OUT/"validation.json",report)
    print(report["heldout"]["all"],report["cases"])


if __name__ == "__main__":
    main()
