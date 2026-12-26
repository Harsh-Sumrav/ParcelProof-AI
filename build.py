"""Compile a self-contained, offline casebook. All decisions come from review.py."""

from evaluate import comparisons
from fixtures import showcase
from learn import ROOT, Mini, json, np
from review import GROUPS, STATES, alternatives, examine, links, side


def frame(c):
    return dict(**examine(c), options=alternatives(c), ref=links(c))


def casebook():
    cases = list(showcase())
    model = Mini()
    with np.load(ROOT / "adapter.npz") as params:
        for c in cases:
            c["frames"] = []
            for day in range(c["cutoff"] - 5, c["cutoff"] + 4):
                c["frames"].append(frame(dict(c, cutoff=day)))
            notes = model.predict([c["claim"] + " [SEP] " + d["note"] for d in c["docs"]], params)
            for d, p in zip(c["docs"], notes):
                d["prob"] = p.round(4).tolist()
                d["direction"] = side(c["task"], d)
            c["request"] = GROUPS[c["task"]]["request"]
    return cases


def build():
    def read(f):
        return json.loads((ROOT / f).read_text())

    results = read("results.json")
    agent = read("agent-results.json")
    bound = read("bound-results.json")
    assert [d["id"] for d in agent["trials"]] == [d["id"] for d in bound["trials"]]
    agent["bound"] = bound["summary"]
    agent["demo"] = bound["demo"]
    cases = casebook()
    assert [d["id"] for d in agent["demo"]] == [c["id"] for c in cases]
    data = dict(
        cases=cases,
        states=STATES,
        study=comparisons(),
        policy=results,
        search=read("passages.json"),
        agent={k: v for k, v in agent.items() if k != "trials"},
    )
    source = (ROOT / "template.html").read_text(encoding="utf8")
    for key, file in [
        ("/*style*/", "style.css"),
        ("/*app*/", "app.js"),
        ("/*ledger*/", "ledger.js"),
    ]:
        source = source.replace(key, (ROOT / file).read_text(encoding="utf8"))
    html = source.replace(
        "/*bundle*/", json.dumps(data, separators=(",", ":")).replace("<", "\\u003c")
    )
    (ROOT / "index.html").write_text(html, encoding="utf8")


if __name__ == "__main__":
    build()
