"""额外挑战集、删除节点实验及冷热缓存计时。模型和阈值固定，不在本脚本更新。"""
from itertools import permutations
from random import Random
from time import perf_counter_ns
from statistics import median
from experiment import OUT, oracle, write_rows, dump, samples
from router import STOPS, NAMES, bounds, search
from linker import clean, load_model
from validate import evaluate, summarize


def stress():
    # 仅抽取主划分中的 30 个测试站。两个端点同时发生同类变化。
    group = sorted({r["group"] for r in samples() if r["split"] == "test"})
    rnd = Random(7351)
    pairs = list(permutations(group,2))
    rnd.shuffle(pairs)
    def mutate(s,k):
        if k == "abbrev":
            en=clean(NAMES[s][2])
            return en[:max(2, (2*len(en)+2)//3)]
        i=rnd.randrange(len(s))
        if k == "extra":
            return s[:i]+rnd.choice("城港東西南北區路大新")+s[i:]
        return s[:i]+s[i+1:]
    rows=[]
    for k in ("abbrev","extra","missing"):
        for a,b in pairs[:100]:
            x, y = mutate(a,k), mutate(b,k)
            rows.append(dict(type=k, query=f"唔該，喺{x}去{y}點搭？", start=a, end=b))
    out=evaluate(rows,load_model())
    write_rows(OUT/"stress.csv",out)
    return summarize(out)


def closure():
    ref=oracle(3)
    report={}
    for closed in ("太子","欣澳"):
        alt=oracle(3,closed)
        unreachable=costlier=same=0
        for (a,b),cost in alt.items():
            best=search(a,b,3,"dual",closed)
            assert (10**7 if best is None else best["cost"]) == cost
            assert cost>=ref[a,b]
            if best is None:
                unreachable+=1
            elif cost>ref[a,b]:
                costlier+=1
            else:
                same+=1
        report[closed]=dict(n=len(alt),same=same,costlier=costlier,unreachable=unreachable)
    return report


def timing():
    # 每次计时在同一解释器内串行完成，耗时包含路径回溯，不含 HTTP。
    rng=Random(421)
    pairs=rng.sample(list(permutations(STOPS,2)),1000)
    trials=[]
    modes=["dijkstra","station","dual","cold"]
    for repeat in range(7):
        rng.shuffle(modes)
        for method in modes:
            cold=method=="cold"
            for name in STOPS:
                bounds(name)
            search_method="dual" if cold else method
            start=perf_counter_ns()
            for a,b in pairs:
                if cold:
                    bounds.cache_clear()
                search(a,b,3,search_method)
            trials.append(dict(run=repeat+1,mode=method,us_per_query=(perf_counter_ns()-start)/1e6))
    write_rows(OUT/"timing.csv",trials)
    return {k:median(r["us_per_query"] for r in trials if r["mode"]==k) for k in modes}


if __name__=="__main__":
    result=dict(stress=stress(),closure=closure(),timing=timing())
    dump(OUT/"stress.json",result)
    print(result)
