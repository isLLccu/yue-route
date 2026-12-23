"""静态路网与三种最短路搜索。依赖 Python 3.10+ 标准库。"""
from collections import defaultdict, deque
from functools import lru_cache
from itertools import combinations
from heapq import heappop, heappush
from pathlib import Path
import json

ROOT = Path(__file__).resolve().parent
CONFIG = json.loads((ROOT / "data/network.json").read_text(encoding="utf8"))
LINES = CONFIG["lines"]
NAMES = {row[0]: row for row in (s.split("\t") for s in
         (ROOT / "data/stations.tsv").read_text(encoding="utf8").splitlines())}
STOPS = sorted(NAMES)
SERVICES, AT, NET = {}, defaultdict(list), defaultdict(list)
STATION_GRAPH, SERVICE_GRAPH = defaultdict(set), defaultdict(set)


def join(u, v, kind):
    # 边字段依次为目标状态、基础代价、换接次数和动作。
    base, change = {"ride": (1, 0), "change": (0, 1), "walk": (2, 1)}[kind]
    for a, b in ((u, v), (v, u)):
        NET[a].append((b, base, change, kind))
        if a[0] != b[0]:
            STATION_GRAPH[a[0]].add(b[0])
        if a[1] != b[1]:
            SERVICE_GRAPH[a[1]].add(b[1])


for code, (name, colour, *paths) in LINES.items():
    for i, path in enumerate(paths):
        serv = code + str(i)
        stations = SERVICES[serv] = path.split()
        assert len(stations) == len(set(stations))
        for station in stations:
            AT[station].append((station, serv))
        for a, b in zip(stations, stations[1:]):
            join((a, serv), (b, serv), "ride")
assert set(AT) == set(STOPS)
for states in AT.values():
    for u, v in combinations(states, 2):
        join(u, v, "change")
for a, b in CONFIG["walks"]:
    for u in AT[a]:
        for v in AT[b]:
            join(u, v, "walk")


def bfs(graph, sources):
    dist = dict.fromkeys(sources, 0)
    queue = deque(dist)
    while queue:
        u = queue.popleft()
        for v in graph[u]:
            if v not in dist:
                dist[v] = dist[u] + 1
                queue.append(v)
    return dist


@lru_cache(None)
def bounds(target):
    return (bfs(STATION_GRAPH, [target]),
            bfs(SERVICE_GRAPH, [l for _, l in AT[target]]))


def search(start, target, penalty=3, method="dual", closed=None):
    """多源、任一终点服务均可到达。closed 仅封锁指定站，保留原图的下界。"""
    if start not in NAMES or target not in NAMES:
        raise ValueError("站名超出当前网络")
    if method not in ("dijkstra", "station", "dual") or penalty < 0:
        raise ValueError("搜索参数错误")
    if closed in (start, target):
        return None
    if method != "dijkstra":
        hs, hl = bounds(target)

    def h(node):
        if method == "dijkstra":
            return 0
        return hs[node[0]] + (penalty * hl[node[1]] if method == "dual" else 0)

    best, prev, heap = {}, {}, []
    expanded = 0
    for u in AT[start]:
        best[u] = (0, 0)
        heappush(heap, (h(u), 0, 0, u))
    while heap:
        _, g, changes, u = heappop(heap)
        if best[u] != (g, changes):
            continue
        expanded += 1
        if u[0] == target:
            path = []
            while u in prev:
                p, action = prev[u]
                path.append((p, u, action))
                u = p
            path.reverse()
            return {"cost": g, "changes": changes, "expanded": expanded, "path": path}
        for v, base, chg, kind in NET[u]:
            if v[0] == closed:
                continue
            pair = (g + base + penalty * chg, changes + chg)
            if pair < best.get(v, (float("inf"), 0)):
                prev[v] = (u, kind)
                best[v] = pair
                heappush(heap, (pair[0] + h(v), *pair, v))
    return None


def segments(result):
    groups = []
    for a, b, kind in result["path"]:
        if kind == "change":
            continue
        if kind == "walk":
            groups.append(dict(stations=[a[0], b[0]], color="#657287", name="步行换接",
                               service=None, toward="", kind=kind))
        elif groups and groups[-1]["service"] == a[1]:
            groups[-1]["stations"].append(b[0])
        else:
            code, route = a[1][:-1], SERVICES[a[1]]
            toward = route[-1] if route.index(b[0]) > route.index(a[0]) else route[0]
            groups.append(dict(stations=[a[0], b[0]], color=LINES[code][1],
                               name=LINES[code][0], service=a[1], toward=toward, kind=kind))
    return groups


def plan(a, b, penalty=3, closed=None):
    trials = {m: search(a, b, penalty, m, closed) for m in ("dijkstra", "station", "dual")}
    best = trials["dual"]
    if not best:
        return None
    assert len({(t["cost"], t["changes"]) for t in trials.values()}) == 1
    return dict(start=a, target=b, penalty=penalty, closed=closed,
                cost=best["cost"], changes=best["changes"], segments=segments(best),
                rides=sum(k == "ride" for _, _, k in best["path"]),
                walks=sum(k == "walk" for _, _, k in best["path"]),
                expanded={m: t["expanded"] for m, t in trials.items()})
