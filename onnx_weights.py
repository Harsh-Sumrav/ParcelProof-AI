"""Small read-only decoder for the pinned MiniLM ONNX initializers. No graph execution."""

import hashlib

import numpy as np


def fields(b):
    i = 0

    def number():
        nonlocal i
        x = shift = 0
        while True:
            y = b[i]
            i += 1
            x |= (y & 127) << shift
            if y < 128:
                return x
            shift += 7

    while i < len(b):
        tag = number()
        if tag % 8 == 0:
            v = number()
        else:
            size = number() if tag % 8 == 2 else {1: 8, 5: 4}[tag % 8]
            v = b[i : i + size]
            i += size
        yield tag >> 3, v


def weights(path):
    raw = path.read_bytes()
    if (
        hashlib.sha256(raw).hexdigest()
        != "afdb6f1a0e45b715d0bb9b11772f032c399babd23bfc31fed1c170afc848bdb1"
    ):
        raise ValueError("Expected project MiniLM v2 ONNX checkpoint")
    graph = next(v for k, v in fields(raw) if k == 7)
    w = {}
    names = {}
    for k, t in fields(graph):
        if k == 1:
            node = list(fields(t))
            ids = [v.decode() for key, v in node if key == 1]
            name = next((v.decode() for key, v in node if key == 3), "")
            if "MatMul" in name and any("quantized" in x for x in ids):
                names[name] = ids
        if k != 5:
            continue
        ts = list(fields(t))
        a = dict(ts)
        name = a[8].decode()
        shape = tuple(v for key, v in ts if key == 1)
        dtype = {1: "<f4", 2: "u1", 3: "i1", 6: "<i4", 7: "<i8"}.get(a[2])
        if dtype is None:
            continue
        if 9 in a:
            x = np.frombuffer(a[9], dtype=dtype)
        elif 4 in a:
            x = np.frombuffer(b"".join(v for key, v in ts if key == 4), dtype=dtype)
        elif 5 in a:
            data = [v for key, v in ts if key == 5]
            if type(data[0]) is bytes:
                numbers = []
                acc = shift = 0
                for b in data[0]:
                    acc |= (b & 127) << shift
                    shift += 7
                    if b < 128:
                        numbers.append(acc)
                        acc = shift = 0
                data = numbers
            x = np.asarray(data).astype(dtype)
        else:
            continue
        if x.size == np.prod(shape):
            w[name] = x.reshape(shape)
    return w, names
