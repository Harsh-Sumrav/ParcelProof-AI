# When should a dispute reviewer trust a delivery record?

## Abstract

This study isolates three failure modes. A receipt can describe a different item, a carrier can retract an earlier scan, and a language model can select an incorrect citation even after retrieval succeeds. A conservative review workflow checks these conditions separately. The experiments use synthetic records throughout. No payment processor supplied data or evaluated this system.

## Protocol

The first suite replays 16 scenario families with 30 variants each. One merchant's order and parcel IDs intentionally overlap with another merchant's. Access scope and day cutoff apply before retrieval. Exact match requires the entire reference set and evidence state. Support means a carrier scan exists, not that the buyer actually received an item.

| Retrieval | Exact / 480 | Unsupported positive decisions |
|---|---:|---:|
| BM25 over order, top two | 30 | 296 |
| Entire order | 60 | 180 |
| Active line graph | 450 | 0 |
| Active line plus correction edges | 480 | 0 |

Every order includes a misleading accessory receipt. The two broad baselines are deliberately disadvantaged. Removing correction handling is the cleanest ablation. It changes the answer in all 30 reversal cases. These are regression checks against the simulator's own semantics.

## Evidence corruption

The stress suite keeps labels fixed while mutating observations. Assigning a second line's parcel to the contested line induced 270 false supports. Withholding support on shared parcels eliminated those 270 and missed 60 legitimate positives. Real shops often consolidate items. Obtain an independent packing slip before treating a shared parcel as conclusive. Removing the carrier's reversal produced 30 false supports even with the guard. A missing event cannot be recovered from this graph alone.

## Retrieval study

A separately authored collection contains 16 document excerpts. Filtering merchant scope and buyer instructions leaves 14 eligible excerpts. Twenty question and reference pairs include paraphrases, separate consignments and ambiguous pickup records. None are sampled from the SQLite generator. The same author created the corpus and questions. There is no independent external annotation.

| Method | Top 1 | Top 3 | Mean reciprocal rank |
|---|---:|---:|---:|
| BM25 | 9/20 | 12/20 | 0.562 |
| MiniLM cosine | 19/20 | 20/20 | 0.967 |
| Reciprocal rank fusion | 11/20 | 19/20 | 0.742 |

The quantized all-MiniLM-L6-v2 encoder uses masked mean pooling and unit normalization. Fusion sums 1/(10 + zero-based rank) for each of the two rankings. Sparse ties inherit document order. For this small collection a brute-force matrix product is sufficient. The dense model's advantage is descriptive. Questions share reference documents, so simple independent-trial intervals would exaggerate precision.

A Qwen2.5 1.5B reader chose one ID from the three dense candidates. The intended record appeared in the top three for every query, yet the model selected it only 6 times. For example, the model preferred the completed pickup over the unopened locker when the buyer explicitly disputed collection. Preserve ranked evidence for an analyst rather than letting this reader replace the ranking.

## Structured generation

The original bounded planner and JSON reader matched 5 of 16 structured cases. A fixed plan with normalized labels, examples and reference aliases matched 6. These workflows change multiple variables and share development examples. Their timing difference includes prefix caching. This comparison cannot identify a causal effect of prompting alone.

Gemini 3.1 Flash-Lite matched both status and the full citation set for 15 of 16 synthetic cases (93.75%) on the first pass. The initial batch consumed 1,764 tokens in 2.37 seconds. Only PP-8434, an unlinked tracking record, disagreed. A fresh call to the same model matched the rules in 1.13 seconds using 198 tokens. The case remained held for human review. The saved file records agreement, not the raw response, so it cannot establish whether the first error involved the status, citations or both.

The second pass received only cases selected by the deterministic verifier. Counting it as an independent perfect score would overstate performance. The benchmark measures agreement on prefiltered evidence, not real-world dispute accuracy. The two API calls and the per-case CPU runs use different batching, prompts and hardware. Their timing is not directly comparable.

## Reproducibility and next study

Run the commands in README.md. Raw outputs are in metrics.json, stress.json, retrieval.json, grounding.json, model_runs.json and comparison.json. No model was fine-tuned. Before claiming generalization, freeze the prompts, obtain separately labeled cases from multiple carriers and split by merchant and time. Evaluate contested labels with two reviewers and report disagreement. Track unsupported-positive rate, missed support, analyst workload and latency together.
