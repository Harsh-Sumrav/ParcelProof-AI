"""Optional checkpoint provisioner for a new computer. Never called by the app."""

import argparse
import hashlib
import shutil
from urllib.request import urlopen

from compare import BASE, MODELS
from encoder import CACHE

SOURCES = {
    "mini.onnx": "Xenova/all-MiniLM-L6-v2/resolve/main/onnx/model_quantized.onnx",
    "tokenizer.json": "Xenova/all-MiniLM-L6-v2/resolve/main/tokenizer.json",
    "smol3": "bartowski/SmolLM2-135M-Instruct-GGUF/resolve/main/SmolLM2-135M-Instruct-Q4_K_M.gguf",
    "qwen3small": "Qwen/Qwen2.5-0.5B-Instruct-GGUF/resolve/main/qwen2.5-0.5b-instruct-q4_k_m.gguf",
    "model": "Qwen/Qwen2.5-1.5B-Instruct-GGUF/resolve/main/qwen2.5-1.5b-instruct-q4_k_m.gguf",
}
PINS = {
    "mini.onnx": "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1",
    "tokenizer.json": "da0e79933b9ed51798a3ae27893d3c5fa4a201126cef75586296df9b4d2c62a0",
}


def check(p, digest):
    with p.open("rb") as f:
        if hashlib.file_digest(f, "sha256").hexdigest() != digest:
            raise ValueError("Checkpoint mismatch " + p.name)


def fetch(name, offline):
    path = BASE / (name + ".gguf") if name in MODELS else CACHE / name
    digest = MODELS[name][1] if name in MODELS else PINS[name]
    if not path.exists() and not offline:
        path.parent.mkdir(exist_ok=True, parents=True)
        tmp = path.with_suffix(".part")
        with (
            urlopen("https://huggingface.co/" + SOURCES[name], timeout=180) as response,
            tmp.open("xb") as f,
        ):
            shutil.copyfileobj(response, f)
        check(tmp, digest)
        tmp.rename(path)
    check(path, digest)
    print("Verified", path.name)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("profile", choices=["reader", "agent", "study"])
    parser.add_argument("--offline", action="store_true")
    args = parser.parse_args()
    for name in (
        list(PINS) + {"reader": [], "agent": ["model"], "study": list(MODELS)}[args.profile]
    ):
        fetch(name, args.offline)
