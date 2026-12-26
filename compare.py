"""Single-token, constrained, zero-shot CPU experiment. No external inference."""

import hashlib
import os
import sys
from pathlib import Path

from learn import ROOT, json, np, stats, time

MODELS = {
    "smol3": ("SmolLM2 135M", "2e8040ceae7815abe0dcb3540b9995eaa1fa0d2ca9e797d0a635ae4433c68c2d"),
    "qwen3small": (
        "Qwen2.5 0.5B",
        "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db",
    ),
    "model": ("Qwen2.5 1.5B", "6a1a2eb6d15622bf3c96857206351ba97e1af16c30d7a74ee38970e434e9407e"),
}
BASE = Path(os.environ.get("PP3_GGUF", ROOT / "gguf"))


def load_model(key):
    from llama_cpp import Llama

    path = BASE / (key + ".gguf")
    with path.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != MODELS[key][1]:
            raise ValueError("Unexpected checkpoint: " + path.name)
    return Llama(
        model_path=str(path),
        n_ctx=1536,
        n_threads=4,
        n_threads_batch=5,
        n_batch=256,
        verbose=False,
        seed=41,
    )


def prompt(claim, note):
    return (
        "<|im_start|>system\nYou check payment disputes. Classify the evidence relative to the claim."
        " A = supports the claim. B = contradicts the claim. C = unclear or insufficient evidence."
        " Reply with one letter only.<|im_end|>\n<|im_start|>user\nClaim: "
        + claim
        + "\nEvidence: "
        + note
        + "<|im_end|>\n<|im_start|>assistant\n"
    )


def run(key):
    from llama_cpp import LlamaGrammar

    model = load_model(key)
    rows = json.loads((ROOT / "reader.json").read_text())["test"]
    ids = []
    ms = []
    tokens = []
    for i, r in enumerate(rows):
        s = prompt(*r["text"].split(" [SEP] "))
        grammar = LlamaGrammar.from_string("root ::= [ABC]", verbose=False)
        start = time.perf_counter()
        result = model(s, max_tokens=1, temperature=0, grammar=grammar)
        ms.append(round(1000 * (time.perf_counter() - start), 2))
        c = result["choices"][0]["text"]
        if c not in ("A", "B", "C"):
            raise ValueError(repr(c))
        ids.append("ABC".index(c))
        tokens.append(result["usage"]["prompt_tokens"])
        if (i + 1) % 20 == 0:
            print(key, i + 1, sum(ms) / 1000, flush=True)
    p = stats(np.array([r["label"] for r in rows]), np.array(ids))
    p.update(
        name=MODELS[key][0],
        predictions=ids,
        latencyMs=ms,
        inputTokens=tokens,
        outputTokens=len(ids),
        percentiles=np.round(np.percentile(ms, [50, 95, 99]), 1).tolist(),
        inputSha=hashlib.sha256(json.dumps([r["text"] for r in rows]).encode()).hexdigest(),
    )
    print(key, p["correct"], p["percentiles"], flush=True)
    (ROOT / (key + ".json")).write_text(json.dumps(p, indent=2))
    model.close()


if __name__ == "__main__":
    for key in sys.argv[1:] or MODELS:
        run(key)
