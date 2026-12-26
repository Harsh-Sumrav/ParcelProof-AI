"""Bounded local tool routing and record-grounded generation. No model calls external services."""

from compare import ROOT, json, load_model, np, time
from evaluate import embeddings, ranking
from fixtures import showcase, suite
from review import CODES, GROUPS, examine, links, scoped, verify

TOOLS = {
    "A": ("checkout", "returns", "recurring"),
    "B": ("delivery", "fulfillment", "quality"),
    "C": ("access",),
}
TOOLS_LABEL = {"A": "Billing ledger", "B": "Fulfillment log", "C": "Access review"}


def complete(model, system, user, rule, limit):
    from llama_cpp import LlamaGrammar

    s = (
        "<|im_start|>system\n"
        + system
        + "<|im_end|>\n<|im_start|>user\n"
        + user
        + "<|im_end|>\n<|im_start|>assistant\n"
    )
    grammar = LlamaGrammar.from_string("root ::= " + rule, verbose=False)
    start = time.perf_counter()
    response = model(s, temperature=0, max_tokens=limit, grammar=grammar)
    return dict(
        text=response["choices"][0]["text"].strip(),
        ms=round((time.perf_counter() - start) * 1000, 1),
        tokens=response["usage"]["prompt_tokens"],
        generated=response["usage"]["completion_tokens"],
    )


def route(model, case):
    source = GROUPS[case["task"]]["source"]
    available = list(TOOLS)
    log = []
    while available:
        spec = "Choose a read-only tool. A billing and payments, B logistics and delivery, C account access. Return one letter."
        msg = case["claim"] + "\nAvailable: " + ", ".join(available)
        if log:
            msg += "\nLast lookup had no relevant records. Try another tool."
        trial = complete(model, spec, msg, "[" + "".join(available) + "]", 1)
        key = trial["text"]
        available.remove(key)
        selected = scoped(case)[0] if source in TOOLS[key] else None
        trial.update(tool=TOOLS_LABEL[key], matched=selected is not None)
        log.append(trial)
        if selected is not None:
            return log, selected
    raise RuntimeError("Tool budget exhausted")


def generate(model, case, records):
    if len(records) > 9:
        raise ValueError("At most 9 visible sources")
    system = (
        "Classify claim using current verified facts for the target only. Output a code and source numbers. "
        "S supports claim, C contradicts, X both, U insufficient, L no unique link. "
        "Examples: S1 C2 X12 U0 L0. Include all decisive sources. Ignore pending and superseded entries."
    )
    a, b = CODES[case["task"]]
    lines = [
        case["claim"],
        f"Target: {case['tx']} {links(case) or 'no unique link'} {GROUPS[case['task']]['source']} day <= {case['cutoff']}",
        f"S means {a}. C means {b}.",
    ]
    for i, d in enumerate(records, 1):
        lines.append(
            f"{i} {d['id']} {d['tx']} {d['ref']} {d['source']} day {d['day']} "
            + ("verified " if d["verified"] else "unverified ")
            + d["fact"]
            + (" replaces " + d["replaces"] if d["replaces"] else "")
        )
    trial = complete(model, system, "\n".join(lines), "[SCXUL] [0-9] [1-9]?", 5)
    s = trial["text"]
    cites = [
        records[int(x) - 1]["id"] if 0 < int(x) <= len(records) else "?" + x
        for x in s[1:]
        if x != "0"
    ]
    proposal = dict(state="SCUXL".index(s[0]), cites=cites)
    if "0" in s[1:] and (s[0] not in "UL" or len(s) != 2):
        proposal["cites"].append("?0")
    trial.update(
        proposal=proposal, context=[d["id"] for d in records], verdict=verify(case, proposal)
    )
    return trial


def investigate(model, case, vec=None):
    log, records = route(model, case)
    variants = {"Graph": records}
    if vec is not None:
        variants.update({"Dense": ranking(case, vec)[:2], "Packet": case["docs"]})
    runs = {name: generate(model, case, docs) for name, docs in variants.items()}
    draft = runs["Graph"]
    final = draft["proposal"] if draft["verdict"] == "Accepted" else None
    return dict(
        id=case["id"], tools=log, runs=runs, accepted=final, reference=examine(case)["cites"]
    )


def bench():
    model = load_model("qwen3small")
    cases = [c for i, (c, _) in enumerate(suite()) if i % 5 == 0 and (i // 5 + i // 60) % 3 == 0]
    vec = embeddings([(c, None) for c in cases])
    log = []
    for i, c in enumerate(cases):
        log.append(investigate(model, c, vec))
        if i % 5 == 4:
            print(i + 1, flush=True)
    summary = {}
    for variant in ["Packet", "Dense", "Graph"]:
        trials = [r["runs"][variant] for r in log]
        summary[variant] = dict(
            accepted=sum(x["verdict"] == "Accepted" for x in trials),
            unsupported=sum(x["verdict"] == "Unsupported citation" for x in trials),
            tokens=sum(x["tokens"] for x in trials),
            output=sum(x["generated"] for x in trials),
            ms=np.round(np.percentile([x["ms"] for x in trials], [50, 95, 99]), 1).tolist(),
        )
    demo = [investigate(model, c) for c in showcase()]
    result = dict(
        summary=summary,
        n=len(log),
        first=sum(len(r["tools"]) == 1 for r in log),
        calls=sum(len(r["tools"]) for r in log),
        trials=log,
        demo=demo,
    )
    (ROOT / "agent-results.json").write_text(json.dumps(result, indent=2))
    print(summary, result["first"], result["calls"], flush=True)
    model.close()


if __name__ == "__main__":
    bench()
