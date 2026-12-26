"""Fit a frozen-head baseline and a rank-4 update to the last MiniLM feed-forward projection."""

import json
import time

from encoder import ROOT, Mini, norm, np, softmax

LABELS = ["supports", "challenges", "unclear"]


def corpus():
    groups = {}
    for line in (ROOT / "evidence.txt").read_text(encoding="utf8").splitlines():
        if not line or line.startswith("#"):
            continue
        if line.startswith("@"):
            k, claim, source, domain, request = line[2:].split(" | ")
            g = groups[k] = dict(
                claim=claim, source=source, domain=domain, request=request, notes=[]
            )
        else:
            notes = line.split("|")
            assert len(notes) == 12, line
            g["notes"].append(notes)
    assert len(groups) == 10 and all(len(x["notes"]) == 3 for x in groups.values())
    return groups


def matrix():
    examples = []
    for k, g in corpus().items():
        for y, choices in enumerate(g["notes"]):
            for i, note in enumerate(choices):
                examples.append(
                    dict(
                        task=k,
                        text=g["claim"] + " [SEP] " + note,
                        label=y,
                        split="train" if i < 6 else "dev" if i < 8 else "test",
                    )
                )
    for s in ("train", "dev", "test"):
        left = {x["text"].split("[SEP] ")[1].lower() for x in examples if x["split"] == s}
        right = {x["text"].split("[SEP] ")[1].lower() for x in examples if x["split"] != s}
        assert not left & right, left & right
    return examples


def stats(y, pred):
    cm = np.bincount(y * 3 + pred, minlength=9).reshape(3, 3)
    return dict(
        correct=int(np.trace(cm)),
        n=len(y),
        macroF1=round(float(np.mean(2 * cm.diagonal() / np.maximum(1, cm.sum(1) + cm.sum(0)))), 4),
        confusion=cm.tolist(),
    )


def step(inputs, params, gamma, beta, y=None):
    h, z, m = inputs
    a, b, w, bias = [params[k] for k in ("A", "B", "W", "bias")]
    low = h @ a
    u = z + low @ b
    normalized = norm(u)
    weights = m / m.sum(1, keepdims=True)
    v = ((normalized * gamma + beta) * weights).sum(1)
    prob = softmax(v @ w + bias)
    if y is None:
        return prob
    loss = -np.log(prob[np.arange(len(y)), y] + 1e-15).mean()
    grad = (prob - np.eye(3, dtype=v.dtype)[y]) / len(y)
    dn = (grad @ w.T)[:, None, :] * weights * gamma
    du = (
        dn - dn.mean(-1, keepdims=True) - normalized * (dn * normalized).mean(-1, keepdims=True)
    ) / np.sqrt(u.var(-1, keepdims=True) + 1e-12)
    return loss, dict(
        A=h.reshape(-1, a.shape[0]).T @ (du @ b.T).reshape(-1, a.shape[1]),
        B=low.reshape(-1, b.shape[0]).T @ du.reshape(-1, b.shape[1]),
        W=v.T @ grad,
        bias=grad.sum(0),
    )


def fit(x, y, split, gamma, beta, tune):
    rng = np.random.default_rng(11)
    p = dict(
        A=rng.normal(0, 0.01, (1536, 4)).astype("f"),
        B=np.zeros((4, 384), "f"),
        W=rng.normal(0, 0.01, (384, 3)).astype("f"),
        bias=np.zeros(3, "f"),
    )
    first = {k: np.zeros_like(v) for k, v in p.items()}
    second = {k: v.copy() for k, v in first.items()}
    dev = np.flatnonzero(split == "dev")
    best = -1
    log = []
    t = 0

    def take(ids):
        return tuple(v[ids] for v in x)

    for epoch in range(16):
        losses = []
        for ids in np.array_split(rng.permutation(np.flatnonzero(split == "train")), 10):
            loss, grads = step(take(ids), p, gamma, beta, y[ids])
            losses.append(loss)
            t += 1
            for k, grad in grads.items():
                if k in ("A", "B") and not tune:
                    continue
                lr = 0.002 if k in ("A", "B") else 0.012
                first[k] = 0.9 * first[k] + 0.1 * grad
                second[k] = 0.999 * second[k] + 0.001 * grad**2
                p[k] -= (
                    lr * (first[k] / (1 - 0.9**t)) / (np.sqrt(second[k] / (1 - 0.999**t)) + 1e-8)
                )
        f1 = stats(y[dev], step(take(dev), p, gamma, beta).argmax(1))["macroF1"]
        log.append([epoch + 1, round(float(np.mean(losses)), 5), f1])
        if f1 > best:
            best = f1
            chosen = {k: v.copy() for k, v in p.items()}
            winner = epoch + 1
    return chosen, dict(epoch=winner, dev=best, curve=log)


def train():
    t = time.perf_counter()
    model = Mini()
    rows = matrix()
    tokens = [x["text"] for x in rows]
    arrays = model.encode(tokens)
    y = np.array([r["label"] for r in rows])
    split = np.array([r["split"] for r in rows])
    ids = np.flatnonzero(split == "test")
    masks = tuple(v[ids] for v in arrays)
    args = model.gamma, model.beta
    runs = {}
    weights = {}
    for name in ["frozen", "adapter"]:
        weights[name], runs[name] = fit(arrays, y, split, *args, name == "adapter")
        np.savez_compressed(ROOT / (name + ".npz"), **weights[name])
    # Choose which variant to use strictly by validation macro F1.
    live = max(runs, key=lambda n: runs[n]["dev"])
    for name, p in weights.items():
        prob = step(masks, p, *args)
        runs[name].update(stats(y[ids], prob.argmax(1)))
        for i, j in enumerate(ids):
            rows[j][name] = [round(float(v), 6) for v in prob[i]]
    results = dict(
        live=live, runs=runs, test=[rows[j] for j in ids], seconds=round(time.perf_counter() - t, 2)
    )
    print(
        live,
        [(k, r["macroF1"], r["correct"], r["dev"]) for k, r in runs.items()],
        results["seconds"],
    )
    (ROOT / "reader.json").write_text(json.dumps(results, indent=2))


if __name__ == "__main__":
    train()
