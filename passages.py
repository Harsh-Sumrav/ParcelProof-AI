"""Single-document retrieval. Untrusted passages cannot enter the case graph."""

import re
from collections import Counter
from io import BytesIO
from math import log

from learn import ROOT, Mini, json, np


def extract(raw, ext):
    if not 0 < len(raw) <= 2_000_000:
        raise ValueError("File size out of bounds")
    if ext == "pdf":
        from pypdf import PdfReader

        pdf = PdfReader(BytesIO(raw))
        if pdf.is_encrypted or len(pdf.pages) > 20:
            raise ValueError("Use an unlocked PDF of up to 20 pages")
        pages = []
        for page in pdf.pages:
            text = page.extract_text() or ""
            if not text.strip():
                raise ValueError("No extractable text on a page")
            pages.append(text)
    elif ext in ("txt", "md"):
        pages = [raw.decode("utf-8-sig")]
    else:
        raise ValueError("Expected PDF, text or Markdown")
    out = []
    for page, text in enumerate(pages, 1):
        words = text.split()
        for i in range(0, len(words), 24):
            if len(out) >= 128:
                raise ValueError("Use a shorter document")
            out.append(
                (
                    f"p{page} · words {i + 1}–{min(i + 32, len(words))}",
                    " ".join(words[i : i + 32])[:600],
                )
            )
            if i + 32 >= len(words):
                break
    if not out:
        raise ValueError("Document is empty")
    return out


def rank(query, docs, qvec, embeddings):
    def tokenize(s):
        return re.findall("[a-z0-9]+", s.lower())

    bags = [Counter(tokenize(d)) for d in docs]
    size = np.array([sum(b.values()) for b in bags])
    scores = np.zeros(len(docs))
    for term in set(tokenize(query)):
        tf = np.array([b[term] for b in bags])
        df = np.count_nonzero(tf)
        idf = log(1 + (len(bags) - df + 0.5) / (df + 0.5))
        scores += idf * tf * 2.2 / (tf + 1.2 * (0.25 + 0.75 * size / max(1, size.mean())))

    def order(x):
        return np.argsort(-x, kind="stable")

    dense = embeddings @ qvec

    # Equal relevance scores receive identical rank contributions.
    def rrf(x):
        return np.array([1 / (61 + np.sum(x > v)) for v in x])

    return dict(bm25=order(scores), dense=order(dense), fusion=order(rrf(scores) + rrf(dense)))


def search(model, query, passages, method="dense"):
    if method not in ("bm25", "dense", "fusion"):
        raise ValueError("Unknown retrieval method")
    if not query.strip() or len(query) > 200:
        raise ValueError("Invalid query")
    docs = [text for _, text in passages]
    vectors = model.vector([query] + docs)
    ranked = rank(query, docs, vectors[0], vectors[1:])
    return [
        dict(
            location=passages[i][0],
            text=docs[i],
            lexical=int(np.where(ranked["bm25"] == i)[0][0]) + 1,
            dense=int(np.where(ranked["dense"] == i)[0][0]) + 1,
        )
        for i in ranked[method][:3]
    ]


def experiment():
    from search_cases import QUERIES, RECORDS

    model = Mini()
    allowed = [i for i, r in enumerate(RECORDS) if r[0] == "BL-41"]
    docs = [RECORDS[i][1] + " " + RECORDS[i][2] for i in allowed]
    vectors = model.vector(docs)
    queries = model.vector([q for q, g in QUERIES])
    rows = []
    for (q, g), v in zip(QUERIES, queries):
        orders = rank(q, docs, v, vectors)
        positions = {
            k: list(map(allowed.__getitem__, order)).index(g) + 1 for k, order in orders.items()
        }
        rows.append(dict(query=q, gold=RECORDS[g][1], ranks=positions))
    summary = {}
    for method in orders:
        ranks = [r["ranks"][method] for r in rows]
        summary[method] = dict(
            top1=ranks.count(1),
            top3=sum(i <= 3 for i in ranks),
            mrr=round(sum(1 / i for i in ranks) / len(ranks), 3),
        )
    print(summary)
    (ROOT / "passages.json").write_text(json.dumps(dict(summary=summary, rows=rows), indent=2))


if __name__ == "__main__":
    experiment()
