"""Evidence policy, bounded investigation and hypothetical evidence requests."""

from copy import deepcopy
from itertools import combinations

from learn import corpus

GROUPS = corpus()
TITLES = [
    "Missing parcel",
    "Short shipment",
    "Duplicate debit",
    "Missing refund",
    "Amount mismatch",
    "Unrecognized charge",
    "Cancelled plan",
    "Carrier discrepancy",
    "Wrong destination",
    "Damaged goods",
]
NAMES = dict(zip(GROUPS, TITLES))
# These are facts from simulated authoritative systems, independent of free-text notes.
CODES = dict(
    zip(
        GROUPS,
        [
            ("return_to_sender", "recipient_handoff"),
            ("received_one", "received_two"),
            ("two_settled", "one_settled"),
            ("credit_failed", "credit_posted"),
            ("above_invoice", "matches_invoice"),
            ("consent_denied", "consent_confirmed"),
            ("renewed_after_end", "last_debit_before_end"),
            ("incompatible_events", "events_reconciled"),
            ("location_differs", "location_matches"),
            ("damage_observed", "inspection_clear"),
        ],
    )
)
STATES = ["Supports claim", "Challenges claim", "Insufficient", "Conflict", "Link required"]


def side(task, doc):
    value = doc["fact"]
    return CODES[task].index(value) if value in CODES[task] else 2


def adjudicate(task, records):
    ids = sorted(r["id"] for r in records if side(task, r) < 2)
    votes = {side(task, r) for r in records} - {2}
    return (3 if len(votes) > 1 else next(iter(votes), 2)), ids


def links(case):
    # A source reference shared by two lines cannot identify a disputed item.
    edges = case["edges"]
    refs = {e["ref"] for e in edges if e["item"] == case["item"] and e["tx"] == case["tx"]}
    if len(refs) != 1:
        return None
    ref = next(iter(refs))
    return ref if len({(e["tx"], e["item"]) for e in edges if e["ref"] == ref}) == 1 else None


def scoped(case, temporal=True):
    ref = links(case)
    notes = {}
    pool = {}
    if len({d["id"] for d in case["docs"]}) != len(case["docs"]):
        raise ValueError("Duplicate document IDs")
    for d in case["docs"]:
        skip = ""
        if ref is None:
            skip = "Ambiguous or missing item link"
        elif d["tx"] != case["tx"]:
            skip = "Different transaction"
        elif d["ref"] != ref:
            skip = "Different item reference"
        elif d["source"] != GROUPS[case["task"]]["source"]:
            skip = "Different source"
        elif not d["verified"]:
            skip = "Unverified origin"
        elif temporal and d["day"] > case["cutoff"]:
            skip = "After cutoff"
        if not skip:
            pool[d["id"]] = d
        notes[d["id"]] = skip or "In scope"
    if temporal:
        valid = {}
        removed = set()
        for d in sorted(pool.values(), key=lambda r: r["day"]):
            old = d["replaces"]
            if old:
                if old not in valid or valid[old]["day"] >= d["day"]:
                    notes[d["id"]] = "Invalid correction target"
                    continue
                removed.add(old)
                notes[old] = "Replaced by " + d["id"]
            valid[d["id"]] = d
        pool = {k: v for k, v in valid.items() if k not in removed}
    return list(pool.values()), notes


def examine(case):
    trace = []

    def log(tool, detail):
        trace.append(dict(tool=tool, detail=detail))

    g = GROUPS[case["task"]]
    ref = links(case)
    log("Resolve item", case["tx"] + " / " + case["item"] + " → " + (ref or "unresolved"))
    pool, reasons = scoped(case)
    if ref is None:
        state, cites = 4, []
        log("Request mapping", "A unique reference is required before reading item records.")
    else:
        log("Read " + g["source"], f"{len(case['docs'])} candidate records in the packet.")
        if any(r["replaces"] for r in case["docs"] if r["ref"] == ref):
            log(
                "Trace corrections",
                "Only earlier records in the same verified scope can be replaced.",
            )
        log("Apply cutoff", f"Day {case['cutoff']} · {len(pool)} eligible records")
        state, cites = adjudicate(case["task"], pool)
        if state == 3:
            log(
                "Escalate conflict", "Both directions remain active. Request source reconciliation."
            )
        if state == 2:
            log("Request evidence", g["request"].capitalize() + " needed.")
    if len(trace) > 5:
        raise RuntimeError("Investigation exceeded step budget")
    return dict(
        state=state, cites=cites, active=[d["id"] for d in pool], trace=trace, reasons=reasons
    )


def verify(case, proposal):
    """Independent output checks. No model-generated facts are added to the packet."""
    rows, _ = scoped(case)
    support, challenge = CODES[case["task"]]
    good = {d["id"] for d in rows if d["fact"] == support}
    bad = {d["id"] for d in rows if d["fact"] == challenge}
    expected = 4 if links(case) is None else 3 if good and bad else 0 if good else 1 if bad else 2
    cites = proposal.get("cites", [])
    if not isinstance(cites, list) or not all(isinstance(x, str) for x in cites):
        return "Invalid citation list"
    if set(cites) - (good | bad):
        return "Unsupported citation"
    if len(cites) != len(set(cites)):
        return "Repeated citation"
    if set(cites) != (good | bad):
        return "Missing citation"
    if proposal.get("state") != expected:
        return "Wrong conclusion"
    return "Accepted"


def alternatives(case):
    """Exhaustively try subsets of one mapping request and one record request.
    Each record can have either substantive outcome. No original packet is edited.
    """
    base = examine(case)
    if base["state"] in (0, 1):
        return []
    task = case["task"]
    g = GROUPS[task]
    requests = ["mapping", "record"] if not links(case) else ["record"]
    found = []
    for size in range(1, len(requests) + 1):
        for ops in combinations(requests, size):
            for result in (0, 1) if "record" in ops else (None,):
                branch = deepcopy(case)
                labels = []
                if "mapping" in ops:
                    labels.append("Unique item mapping")
                    branch["edges"] = [
                        e
                        for e in branch["edges"]
                        if e["ref"] != case["target"]
                        and (e["tx"], e["item"]) != (case["tx"], case["item"])
                    ]
                    branch["edges"].append(
                        dict(tx=case["tx"], item=case["item"], ref=case["target"])
                    )
                if "record" in ops:
                    labels.append(g["request"].capitalize())
                    # Assume an authoritative reconciliation specifically supersedes each opposing fact.
                    prior = examine(branch)
                    opposite = [
                        d["id"]
                        for d in branch["docs"]
                        if d["id"] in prior["cites"] and side(task, d) != result
                    ]
                    if len(opposite) > 1:
                        continue
                    branch["docs"].append(
                        dict(
                            id="SIM",
                            tx=case["tx"],
                            ref=case["target"],
                            day=case["cutoff"],
                            verified=True,
                            source=g["source"],
                            replaces=next(iter(opposite), None),
                            fact=CODES[task][result],
                            note=g["notes"][result][0],
                        )
                    )
                check = examine(branch)
                if check["state"] in (0, 1):
                    found.append(
                        dict(
                            requests=labels,
                            assumption=branch["docs"][-1]["note"]
                            if "record" in ops
                            else "Registry confirms " + case["target"],
                            state=check["state"],
                            cites=check["cites"],
                            replaces=branch["docs"][-1]["replaces"] if "record" in ops else None,
                        )
                    )
        if found:
            break
    return found
