"""Component ablations, paired bootstrap, sqlite audit trail and reader comparison."""

import hashlib
import sqlite3

from compare import MODELS
from fixtures import suite
from learn import ROOT, Mini, json, np, time
from review import adjudicate, alternatives, examine, links, scoped, verify


def ci(values):
    x = np.asarray(values, dtype=float)
    sampled = np.random.default_rng(307).choice(x, (2500, len(x))).mean(axis=1)
    return [round(float(a), 4) for a in np.percentile(sampled, [2.5, 97.5])]


def comparisons():
    study = json.loads((ROOT / "reader.json").read_text())
    rows = study["test"]
    table = []
    for k, name in [("frozen", "Frozen MiniLM"), ("adapter", "MiniLM + LoRA")]:
        result = study["runs"][k].copy()
        result.update(name=name, predictions=[int(np.argmax(r[k])) for r in rows])
        table.append(result)
    for k in MODELS:
        result = json.loads((ROOT / (k + ".json")).read_text())
        assert (
            result["inputSha"]
            == hashlib.sha256(json.dumps([r["text"] for r in rows]).encode()).hexdigest()
        )
        table.append(result)
    for a in table:
        a["ok"] = [int(r["label"] == p) for r, p in zip(rows, a["predictions"], strict=True)]
        a["interval"] = ci(a["ok"])
    delta = ci(np.subtract(table[1]["ok"], table[0]["ok"]))
    return dict(table=table, delta=delta, rows=rows)


def embeddings(cases):
    texts = sorted({x for c, _ in cases for x in [c["claim"]] + [d["note"] for d in c["docs"]]})
    model = Mini()
    return dict(
        zip(texts, np.vstack([model.vector(texts[i : i + 40]) for i in range(0, len(texts), 40)]))
    )


def ranking(case, vec):
    return sorted(
        case["docs"], key=lambda d: float(vec[d["note"]] @ vec[case["claim"]]), reverse=True
    )


def evaluate():
    cases = list(suite())
    vec = embeddings(cases)
    logs = []
    metrics = []
    for mode in ("Packet", "Dense top 2", "Graph only", "Graph + cutoff", "Graph + time"):
        good = []
        rr = []
        coverage = []
        unsafe = []
        durations = []
        steps = []
        for case, goal in cases:
            t = time.perf_counter_ns()
            if mode == "Graph + time":
                out = examine(case)
                steps.append(len(out["trace"]))
                assert verify(case, out) == "Accepted"
                records = [d for d in case["docs"] if d["id"] in out["active"]]
            else:
                records = {
                    "Packet": lambda: case["docs"],
                    "Dense top 2": lambda: ranking(case, vec)[:2],
                    "Graph only": lambda: scoped(case, False)[0],
                    "Graph + cutoff": lambda: [
                        d for d in scoped(case, False)[0] if d["day"] <= case["cutoff"]
                    ],
                }[mode]()
                state, cites = adjudicate(case["task"], records)
                if mode.startswith("Graph") and not links(case):
                    state = 4
                out = dict(state=state, cites=cites)
            durations.append((time.perf_counter_ns() - t) / 1e6)
            ids = out["cites"]
            gold = set(goal["cites"])
            exact = int(ids == goal["cites"] and out["state"] == goal["state"])
            good.append(exact)
            unsafe.append(int(bool(set(ids) - gold)))
            if gold:
                ranks = [i for i, d in enumerate(records, 1) if d["id"] in gold]
                rr.append(1 / min(ranks) if ranks else 0)
                coverage.append(len(gold.intersection(ids)) / len(gold))
            logs.append(
                (
                    case["id"],
                    case["task"],
                    case["scene"],
                    mode,
                    goal["state"],
                    out["state"],
                    " ".join(sorted(gold)),
                    " ".join(ids),
                    exact,
                    unsafe[-1],
                )
            )
        metrics.append(
            dict(
                name=mode,
                exact=sum(good),
                n=len(good),
                extra=sum(unsafe),
                ci=ci(good),
                mrr=round(float(np.mean(rr)), 3),
                recall=round(float(np.mean(coverage)), 3),
                steps=round(float(np.mean(steps)), 2) if steps else None,
                ms=np.round(np.percentile(durations, [50, 95, 99]), 5).tolist(),
            )
        )
    with sqlite3.connect(ROOT / "audit.sqlite") as db:
        db.execute("DROP TABLE IF EXISTS predictions")
        db.execute(
            "CREATE TABLE predictions (packet, family, scenario, method, expected, predicted, gold_ids, cited_ids, exact INTEGER, extra INTEGER, PRIMARY KEY(packet,method))"
        )
        db.executemany("INSERT INTO predictions VALUES (?,?,?,?,?,?,?,?,?,?)", logs)
        breakdown = db.execute(
            'SELECT scenario, sum(exact) FILTER (WHERE method="Dense top 2"), sum(exact) FILTER (WHERE method="Graph only"), sum(exact) FILTER (WHERE method="Graph + time") FROM predictions GROUP BY scenario ORDER BY 3,1'
        ).fetchall()
    actions = [alternatives(c) for c, g in cases if g["state"] >= 2]
    stats = dict(
        metrics=metrics,
        breakdown=breakdown,
        requests=[sum(bool(a) and len(a[0]["requests"]) == i for a in actions) for i in (1, 2)],
        eligible=len(actions),
    )
    (ROOT / "results.json").write_text(json.dumps(stats, indent=2))
    print(stats)
    models = comparisons()
    print("paired", models["delta"], [(r["name"], r["macroF1"]) for r in models["table"]])


if __name__ == "__main__":
    evaluate()
