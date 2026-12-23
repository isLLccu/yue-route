"""将文字问句转换成可检查的站名候选。排序后估计首选候选是否可靠。"""
import json
import math
import re
import unicodedata
from functools import lru_cache
from router import ROOT, NAMES

MODEL = ROOT / "data/model.json"
# 简繁并存时亦可按字归并。保留繁体站名作为图中的唯一标识。
CHARS = str.maketrans({s: t for trad, simp, *_ in NAMES.values() for t, s in zip(trad, simp)})


def clean(text):
    x = unicodedata.normalize("NFKC", text).strip().lower()
    x = re.sub(r"[\s・，,。.?？！!、~～]+", "", x)
    return x.translate(CHARS)


def parse(q):
    s = clean(q)
    s = re.sub(r"^(?:唔該晒|唔該|唔该|麻煩|麻烦|請問|请问|想問下|想问下|我而家|我想|我|由|從|从|喺|响|在|係|系|起點|起点|:)+", "", s)
    # 先去掉带“去”的句尾，避免把“怎么去”再切成一个终点。
    s = re.sub(r"(?:點樣去|点样去|點去|点去|怎麼去|怎么去|如何去)(?:呢|啊|呀|吖|喎)*$", "", s)
    parts = re.split(r"(?:出發去|出发去|想去|要去|去到|點樣去|点样去|點去|点去|怎麼去|怎么去|如何去|去|到|往|至|→|->)", s)
    if len(parts) != 2:
        raise ValueError("请写出两个站名，例如「喺金鐘去旺角點搭？」")
    a, b = parts
    a = re.sub(r"(?:站|出發|出发|搭地鐵|搭地铁|搭港鐵|搭港铁)+$", "", a)
    b = re.sub(r"(?:點樣搭港鐵|點樣搭地鐵|點樣搭|點樣行|點去|點搭車|點搭|點行|点样搭|点搭|怎麼去|怎么走|如何乘车|要轉幾次車|要轉幾次|要換幾次車|要转几次|搭咩線|有咩路線|呢|啊|呀|吖|喎|站)+$", "", b)
    if not a or not b or len(a) > 40 or len(b) > 40:
        raise ValueError("起点和终点各需一个站名，请检查输入。")
    return a, b


def edit(s, t):
    if s == t:
        return 0
    row = list(range(len(t) + 1))
    for i, a in enumerate(s, 1):
        nxt = [i]
        for j, b in enumerate(t, 1):
            nxt.append(min(nxt[-1] + 1, row[j] + 1, row[j - 1] + (a != b)))
        row = nxt
    return row[-1]


def latin(x):
    return x.isascii()


FORMS = {key: sorted({clean(x) for x in row}) for key, row in NAMES.items()}


@lru_cache(5000)
def rank(token):
    candidates = []
    for name, forms in FORMS.items():
        vals = [(1 - edit(token, x) / max(len(token), len(x)), x) for x in forms
                if latin(x) == latin(token)]
        if vals:
            score, form = max(vals)
            candidates.append((name, score, form))
    candidates.sort(key=lambda x: (-x[1], x[0]))
    return tuple(candidates[:3])


FEATURES = ("bias", "score", "margin", "exact", "length", "latin", "tied", "length_diff")


def features(token):
    top, second, _ = rank(token)
    s = top[1]
    return (1, s, s - second[1], int(s == 1), min(len(token) / 8, 1), int(latin(token)),
            int(abs(s - second[1]) < 1e-10), min(abs(len(token) - len(top[2])) / 3, 1))


def probability(x, weights):
    z = sum(a * b for a, b in zip(x, weights))
    return 1 / (1 + math.exp(-max(-40, min(z, 40))))


def fit(xs, ys, steps=1400, rate=1.0, l2=0.003):
    # 全批量梯度下降，均值交叉熵 + L2（不惩罚截距）
    w = [0.0] * len(xs[0])
    cols = tuple(zip(*xs))
    for _ in range(steps):
        residual = [probability(x, w) - y for x, y in zip(xs, ys)]
        grad = [sum(x * r for x, r in zip(col, residual)) / len(ys)
                + (l2 * w[i] if i else 0) for i, col in enumerate(cols)]
        w = [a - rate * b for a, b in zip(w, grad)]
    return w


def resolve(token, model):
    top = rank(token)
    p = probability(features(token), model["weights"])
    return {"token": token, "name": top[0][0], "exact": top[0][1] == 1,
            "confidence": p, "accepted": p >= model["threshold"],
            "candidates": [{"name": n, "score": s} for n, s, _ in top if s > 0]}


def load_model():
    return json.loads(MODEL.read_text(encoding="utf8"))


def link(q, model):
    a, b = parse(q)
    x, y = resolve(a, model), resolve(b, model)
    return {"from": x, "to": y, "accepted": x["accepted"] and y["accepted"],
            "threshold": model["threshold"]}


CANONICAL = {clean(x): x for x in NAMES}
assert len(CANONICAL) == len(NAMES)


def review(item):
    """候选初排完成后，对非精确的中文串枚举单次邻位对调或相邻重字删除。"""
    x = item["token"]
    if item["exact"] or latin(x):
        return item
    hits = set()
    for i in range(len(x) - 1):
        if x[i] == x[i+1]:
            v = x[:i] + x[i+1:]
        else:
            v = x[:i] + x[i+1] + x[i] + x[i+2:]
        if v in CANONICAL:
            hits.add(CANONICAL[v])
    if not hits:
        return item
    return {**item, "initial": item["name"], "repair": sorted(hits),
            "accepted": len(hits) == 1, "name": sorted(hits)[0]}


def interpret(q, model):
    result = link(q, model)
    for side in ("from", "to"):
        result[side] = review(result[side])
    result["accepted"] = result["from"]["accepted"] and result["to"]["accepted"]
    return result
