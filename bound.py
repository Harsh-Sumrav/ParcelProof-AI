"""Second design: select a finding, bind every decisive ID directly from the tool."""

from agent import ROOT, complete, json, load_model, np, route, showcase, suite
from review import links, side, verify


def render(model, case):
    log, docs = route(model, case)
    decisive = [d for d in docs if side(case["task"], d) < 2]
    tokens = ["support" if side(case["task"], d) == 0 else "challenge" for d in decisive]
    status = "linked" if links(case) else "missing"
    content = " + ".join(tokens) or "none"
    system = (
        "Summarize a verified evidence list with one letter. A = supports only. B = challenges only. "
        "C = no decisive evidence. D = conflicting evidence. E = missing link. "
        "A missing link takes priority.\n"
        "linked | support => A\nlinked | challenge => B\nlinked | none => C\n"
        "linked | support + challenge => D\nmissing | none => E"
    )
    result = complete(model, system, f"{status} | {content} =>", "[ABCDE]", 1)
    draft = dict(state="ABCDE".index(result["text"]), cites=sorted(d["id"] for d in decisive))
    result.update(proposal=draft, context=[d["id"] for d in docs], verdict=verify(case, draft))
    return dict(
        id=case["id"],
        tools=log,
        runs={"Graph": result},
        accepted=draft if result["verdict"] == "Accepted" else None,
    )


def bench():
    model = load_model("model")
    selected = [c for i, (c, _) in enumerate(suite()) if i % 5 == 0 and (i // 5 + i // 60) % 3 == 0]
    rows = []
    for i, c in enumerate(selected + list(showcase())):
        rows.append(render(model, c))
        if (i + 1) % 10 == 0:
            print(i + 1, flush=True)
    n = len(selected)
    trial = rows[:n]

    def aggregate(r, k):
        return sum(s[k] for s in r["tools"] + [r["runs"]["Graph"]])

    times = [aggregate(r, "ms") for r in trial]
    summary = dict(
        n=n,
        accepted=sum(r["accepted"] is not None for r in trial),
        first=sum(len(r["tools"]) == 1 for r in trial),
        calls=sum(len(r["tools"]) for r in trial),
        tokens=sum(aggregate(r, "tokens") for r in trial),
        output=sum(aggregate(r, "generated") for r in trial),
        ms=np.round(np.percentile(times, [50, 95, 99]), 1).tolist(),
    )
    print(summary, flush=True)
    (ROOT / "bound-results.json").write_text(
        json.dumps(dict(summary=summary, trials=trial, demo=rows[n:]), indent=2)
    )
    model.close()


if __name__ == "__main__":
    bench()
