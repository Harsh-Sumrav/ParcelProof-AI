"""Local MiniLM inference, exposing the final feed-forward projection for tuning."""

import os

os.environ["OPENBLAS_NUM_THREADS"] = "3"
import json
import math
import re
import unicodedata
from pathlib import Path

import numpy as np

from onnx_weights import weights

ROOT = Path(__file__).resolve().parent
CACHE = Path(os.environ.get("PP3_MODELS", ROOT / "models"))


def norm(x):
    d = x - x.mean(-1, keepdims=True)
    return d / np.sqrt((d * d).mean(-1, keepdims=True) + 1e-12)


def softmax(x):
    e = np.exp(x - x.max(-1, keepdims=True))
    return e / e.sum(-1, keepdims=True)


def pooled(x, mask, gamma, beta):
    return ((norm(x) * gamma + beta) * mask).sum(1) / mask.sum(1)


class Mini:
    def __init__(self):
        self.vocab = json.loads((CACHE / "tokenizer.json").read_text(encoding="utf8"))["model"][
            "vocab"
        ]
        w, names = weights(CACHE / "mini.onnx")

        def unpack(k):
            return (w[k + "_quantized"].astype("f") - w[k + "_zero_point"]) * w[k + "_scale"]

        self.emb = [
            unpack("embeddings." + k + "_embeddings.weight")
            for k in ["word", "position", "token_type"]
        ]
        self.w = w
        for n, args in names.items():
            if n.endswith("/MatMul_quant"):
                w[n[1 : -len("/MatMul_quant")].replace("/", ".") + ".weight"] = unpack(
                    args[1][:-10]
                )
        self.gamma = w["encoder.layer.5.output.LayerNorm.weight"]
        self.beta = w["encoder.layer.5.output.LayerNorm.bias"]

    def tokenize(self, s):
        ids = [101]
        clean = "".join(
            c for c in unicodedata.normalize("NFD", s.lower()) if unicodedata.category(c) != "Mn"
        )
        for word in re.findall(r"\[sep\]|[a-z0-9]+|[^\s\w]", clean):
            if word == "[sep]":
                ids.append(102)
                continue
            pieces = []
            i = 0
            while i < len(word):
                for j in range(len(word), i, -1):
                    key = ("##" if i else "") + word[i:j]
                    if key in self.vocab:
                        pieces.append(self.vocab[key])
                        i = j
                        break
                else:
                    pieces = [100]
                    break
            ids.extend(pieces)
        return ids[:63] + [102]

    def encode(self, texts):
        words = [self.tokenize(t) for t in texts]
        length = max(map(len, words))
        ids = np.array([row + [0] * (length - len(row)) for row in words])
        mask = (ids != 0).astype("f")[:, :, None]
        w = self.w

        def ln(x, k):
            return norm(x) * w[k + ".weight"] + w[k + ".bias"]

        x = ln(
            self.emb[0][ids] + self.emb[1][None, :length] + self.emb[2][0], "embeddings.LayerNorm"
        )
        for i in range(6):
            pre = f"encoder.layer.{i}."

            def linear(a, name):
                return a @ w[pre + name + ".weight"] + w[pre + name + ".bias"]

            q, k, v = [
                linear(x, "attention.self." + name)
                .reshape(len(words), length, 12, 32)
                .transpose(0, 2, 1, 3)
                for name in ["query", "key", "value"]
            ]
            scores = (
                q @ k.swapaxes(-1, -2) / math.sqrt(32)
                + (mask[:, None, :, 0][:, :, None, :] - 1) * 1e4
            )
            attended = (softmax(scores) @ v).transpose(0, 2, 1, 3).reshape(x.shape)
            x = ln(
                x + linear(attended, "attention.output.dense"), pre + "attention.output.LayerNorm"
            )
            h = linear(x, "intermediate.dense")
            h = 0.5 * h * (1 + np.tanh(0.79788456 * (h + 0.044715 * h * h * h)))
            z = x + linear(h, "output.dense")
            x = ln(z, pre + "output.LayerNorm")
        return h, z, mask

    def vector(self, txt):
        _, z, m = self.encode(txt)
        x = pooled(z, m, self.gamma, self.beta)
        return x / np.maximum(np.linalg.norm(x, axis=-1, keepdims=True), 1e-8)

    def predict(self, txt, params):
        h, z, m = self.encode(txt)
        y = pooled(z + (h @ params["A"]) @ params["B"], m, self.gamma, self.beta)
        return softmax(y @ params["W"] + params["bias"])
