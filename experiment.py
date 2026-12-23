"""复现站名识别、受控扰动、全站对搜索和独立的最优性核验。"""
import argparse
import csv
import json
from collections import Counter
from itertools import permutations
from random import Random
from statistics import mean, median
from router import STOPS, NAMES, ROOT, NET, AT, SERVICES, search, bounds
from linker import (MODEL, FEATURES, features, rank, parse, fit, probability, clean, link)

OUT = ROOT / "results"
SEED = 20261216
FORMS = ["由{}去{}點搭？", "喺{}去{}要轉幾次車？", "从{}到{}怎么走？",
         "唔該，{}去{}點樣搭？", "{} → {}", "我而家喺{}，想去{}呀"]
MUTATIONS = ("trad", "simp", "en", "zh_del", "zh_sub", "zh_dup", "zh_swap",
             "en_del", "en_sub", "en_swap", "unlisted", "place")


def write_rows(path, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=rows[0])
        writer.writeheader()
        writer.writerows(rows)


def dump(path, data):
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8")


def change(s, kind, rnd):
    places = [i for i in range(len(s)-1) if s[i] != s[i+1]] if kind == "swap" else list(range(len(s)))
    i = rnd.choice(places)
    if kind == "swap":
        return s[:i] + s[i+1] + s[i] + s[i+2:]
    if kind == "sub":
        pool = "abcdefghijklmnopqrstuvwxyz" if s.isascii() else "東西南北城田灣塘門角山海港水河大太九中"
        part = rnd.choice(pool.replace(s[i], ""))
    else:
        part = s[i]*2 if kind == "dup" else ""
    return s[:i] + part + s[i+1:]


def samples(seed=SEED):
    rnd = Random(seed)
    stops = STOPS.copy()
    rnd.shuffle(stops)
    for split, group in (("train", stops[:45]), ("dev", stops[45:65]), ("test", stops[65:])):
        for name in group:
            t, s, e = NAMES[name][:3]
            for k, kind in enumerate(MUTATIONS):
                other = rnd.choice([x for x in group if x != name])
                if kind in ("trad", "simp", "en"):
                    raw = (t, s, e)[k]
                elif kind in ("unlisted", "place"):
                    # 拟造未收录的站或地点，不给它们分配任何图内实体。
                    raw = name + rnd.choice(["北", "南", "新城", "中心"] if kind == "unlisted"
                                            else ["碼頭", "廣場", "巴士總站旁", "商場"])
                    if raw in NAMES:
                        raw += "新城"
                else:
                    lang, op = kind.split("_")
                    raw = change(t if lang == "zh" else clean(e), op, rnd)
                truth = "" if kind in ("unlisted", "place") else name
                x, y = (raw, other) if k % 2 == 0 else (other, raw)
                a, b = (truth, other) if k % 2 == 0 else (other, truth)
                query = rnd.choice(FORMS).format(x, y)
                tokens = parse(query)
                assert tokens == (clean(x), clean(y)), (query, tokens, x, y)
                focus = tokens[k % 2]
                yield dict(split=split, group=name, kind=kind, query=query,
                           start=a, end=b, token=focus, truth=truth, first=rank(focus)[0][0])


def score(rows, conf, th):
    accepted = [r for r, p in zip(rows, conf) if p >= th]
    correct = sum(r["truth"] == r["first"] for r in accepted)
    n, a = len(rows), len(accepted)
    return dict(n=n, accepted=a, correct=correct, wrong=a-correct, defer=n-a,
                coverage=a/n, risk=(a-correct)/a if a else None,
                correct_rate=correct/n,
                false_open=sum(not r["truth"] for r in accepted))


def tune(dev, conf, budget=0.02):
    # 仅在验证集选覆盖率最高且错误率不超过预算的阈值，同覆盖率优先较高阈值。
    good = []
    for i in range(101):
        threshold = i/100
        stat = score(dev, conf, threshold)
        if stat["accepted"] and stat["risk"] <= budget:
            good.append((stat["accepted"], threshold))
    return max(good)[1] if good else 1.01


def language(seed=SEED, save=True):
    rows = list(samples(seed))
    tr, dv, te = [[r for r in rows if r["split"] == part] for part in ("train", "dev", "test")]
    xs = [features(r["token"]) for r in tr]
    labels = [int(r["first"] == r["truth"]) for r in tr]
    weights = fit(xs, labels)
    # 消融版本去掉能直接描述候选间竞争的两项。
    reduced = fit([x[:2]+(0,)+x[3:6]+(0,)+x[7:] for x in xs], labels)
    reduced[2] = reduced[6] = 0
    metrics = {}
    for method in ("exact", "always", "score", "ablation", "full"):
        def values(part):
            if method in ("exact", "always", "score"):
                return [rank(r["token"])[0][1] for r in part]
            return [probability(features(r["token"]), weights if method == "full" else reduced)
                    for r in part]
        th = {"exact": 1, "always": 0}.get(method)
        if th is None:
            th = tune(dv, values(dv))
        metrics[method] = {"threshold": th, "dev": score(dv, values(dv), th),
                           "test": score(te, values(te), th)}
    if not save:
        return metrics
    model = dict(features=FEATURES, weights=weights, threshold=metrics["full"]["threshold"])
    dump(MODEL, model)
    for r in rows:
        pred = link(r["query"], model)
        r["p"] = probability(features(r["token"]), weights)
        r["answer"] = int(pred["accepted"])
        r["right"] = int(pred["accepted"] and
                         (pred["from"]["name"],pred["to"]["name"]) == (r["start"], r["end"]))
        # 对照问句与单个扰动站的评估，另一站精确无误。
        assert r["answer"] == (r["p"] >= model["threshold"])
        assert r["right"] == (r["answer"] and r["truth"] == r["first"])
    write_rows(OUT / "queries.csv", rows)
    breakdown = {}
    for kind in MUTATIONS:
        part = [r for r in te if r["kind"] == kind]
        breakdown[kind] = score(part, [r["p"] for r in part], model["threshold"])
    curve = []
    for i in range(101):
        curve.append(dict(threshold=i/100, **score(te, [r["p"] for r in te], i/100)))
    write_rows(OUT/"curve.csv", curve)
    return {"seed": seed, "metrics": metrics, "breakdown": breakdown,
            "model": model, "ablation_weights": reduced}


def oracle(penalty, closed=None):
    # 单独计算 Floyd–Warshall 代价矩阵，不复用优先队列或启发信息。
    ids = {v: i for i, v in enumerate(NET)}
    n = len(ids)
    d = [[10**7] * n for _ in range(n)]
    for u, i in ids.items():
        d[i][i] = 0
        for v, base, chg, _ in NET[u]:
            if closed in (u[0], v[0]):
                continue
            d[i][ids[v]] = base + penalty * chg
    for k in range(n):
        for i in range(n):
            di, dk, dist = d[i], d[k], d[i][k]
            if dist >= 10**7:
                continue
            for j in range(n):
                if di[j] > dist + dk[j]:
                    di[j] = dist + dk[j]
    return {(a, b): min(d[ids[x]][ids[y]] for x in AT[a] for y in AT[b])
            for a, b in permutations(STOPS, 2) if closed not in (a,b)}


def routing():
    methods = ["dijkstra", "station", "dual"]
    stats, allrows = {}, []
    for w in (0, 3, 8):
        ref = oracle(w)
        chunk = []
        for (a,b), cost in ref.items():
            trials = [search(a, b, w, m) for m in methods]
            if not all(t and t["cost"] == cost for t in trials):
                raise AssertionError((a, b, w, cost, trials))
            assert len({t["changes"] for t in trials}) == 1
            r = trials[-1]
            row = dict(penalty=w, start=a, end=b, cost=cost, changes=r["changes"],
                       rides=sum(k=="ride" for _,_,k in r["path"]),
                       walks=sum(k=="walk" for _,_,k in r["path"]))
            for m, trial in zip(methods, trials):
                row[m] = trial["expanded"]
            chunk.append(row)
        allrows.extend(chunk)
        stats[w] = {"n": len(chunk), "verified": len(chunk),
                    "avg_changes": mean(r["changes"] for r in chunk),
                    "avg_rides": mean(r["rides"] for r in chunk),
                    "change_counts": dict(Counter(r["changes"] for r in chunk))}
        for key in methods:
            counts = [r[key] for r in chunk]
            stats[w][key] = dict(mean=mean(counts), median=median(counts),
                                  p95=sorted(counts)[(95*len(counts)+99)//100-1],
                                  total=sum(counts))
    write_rows(OUT/"routes.csv", allrows)
    return stats


def repeat():
    rows = []
    for seed in range(SEED, SEED+5):
        for key, m in language(seed, False).items():
            rows.append(dict(seed=seed, method=key, threshold=m["threshold"], **m["test"]))
    write_rows(OUT/"repeated.csv", rows)
    return {key: {metric: mean(r[metric] for r in rows if r["method"] == key)
                  for metric in ("coverage", "risk", "correct_rate")}
            for key in ("score","ablation","full")}


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--quick", action="store_true", help="只跑主划分与语言模型")
    opt = parser.parse_args()
    OUT.mkdir(exist_ok=True)
    report = language()
    if not opt.quick:
        report["network"] = dict(stations=len(STOPS), services=len(SERVICES),
                                 states=len(NET), edges=sum(map(len,NET.values()))//2)
        report["routing"] = routing()
        report["repeated"] = repeat()
        dump(OUT/"summary.json", report)
    print(json.dumps(report, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
