# ParcelProof AI 3.0 experiment report

## 1. Evidence policy and counterfactual requests

The test oracle in `fixtures.py` assigns a finding and expected document IDs before shuffling the packet and injecting distractors. A seeded cross product covers 10 dispute families, 12 scenario templates and five variations, giving 600 packets. All are generated. They exercise a known policy and share the same fact vocabulary with the engine. They are neither independent customer cases nor a blind human assessment.

A match requires **both** the correct finding and the exact set of decisive IDs. The system checks transaction, item uniqueness, source, verified flag and cutoff day. Corrections point to a strictly earlier record in the same verified scope. Missing or ambiguous links block a decision. Simultaneous opposing facts yield conflict. A verified flag is input in this simulation. The software does not establish authenticity.

| Context | Exact / 600 | Packets with extra IDs | Evidence recall | MRR |
|---|---:|---:|---:|---:|
| Use the entire packet | 0 | 600 | 1.000 | .499 |
| Two nearest note vectors | 15 | 585 | .432 | .440 |
| Scope and source only | 169 | 431 | 1.000 | .735 |
| Add cutoff | 400 | 200 | 1.000 | .853 |
| Add correction chains | 600 | 0 | 1.000 | 1.000 |

The packet baseline is deliberately permissive. Each packet contains at least two distractors. Every approach uses the same structured fact interpretation after retrieval. Neither a text search nor the packet baseline sees the graph constraints. The cleanest comparison is cutoff versus correction chains, where a single mechanism changes. Four groups of 50 packets improve, covering replacement, withdrawal, second correction and invalid cross-reference correction.

Recall averages the share of gold IDs retained per packet with a non-empty reference set. Mean reciprocal rank averages one divided by the rank of the first expected record, or zero if missing. The vector approach uses similarity order. The graph filters retain packet order. The last column primarily measures filtering in that setting.

The 3,000 rows in `audit.sqlite` can be queried with `analysis.sql`. For example, the following query returns the per-scenario difference.

```sql
SELECT a.scenario, sum(b.exact - a.exact) AS net_change
FROM predictions a JOIN predictions b ON a.packet = b.packet
WHERE a.method = 'Graph + cutoff' AND b.method = 'Graph + time'
GROUP BY a.scenario ORDER BY net_change DESC;
```

For each unresolved case, the request planner clones the packet and tries increasing subset sizes. The allowed requests are a corrected item mapping and an authoritative record, with two possible substantive directions. Reconciliation can explicitly replace at most one opposing fact. The search stops at the first subset size permitting a single direction. In this constructed suite, 300 of 350 unresolved cases admit a one-request simulation and 50 need two. This is a conditional possibility under the specified assumptions. It estimates neither the probability of receiving a document nor how a real reviewer should rule.

## 2. Reading claim–note pairs

`evidence.txt` contains 10 fixed claims with 12 authored notes for each of three relations. Each group uses six training notes, two validation notes and four test notes. Totals are 180, 60 and 120. Exact note overlap across splits is checked. Wording can remain similar, claim templates repeat, and there is no second annotator. A held-out example tests new note phrasing for a familiar claim.

The implementation decodes one pinned quantized MiniLM checkpoint, dequantizes weights and runs six transformer layers in NumPy. It uses English WordPiece, 64 tokens, single segment IDs and approximate GELU. This specialized reader does not implement the full ONNX runtime. Both heads begin from the same initialization. The adapter adds an update `hAB` at the last feed-forward projection before residual normalization. Matrices have dimensions 1536 × 4 and 4 × 384, totaling 7,680 adapter parameters. The separate 384 × 3 classifier and three biases add 1,155. The frozen baseline fits the classifier alone. The tests compare gradients to centered finite differences.

Training uses Adam, seed 11, 16 epochs and ten mini-batches per epoch. Head learning rate is 0.012 and adapter learning rate is 0.002. Checkpoint selection uses validation macro F1. Best epochs are 13 for the frozen head and 5 for the adapter. No test labels enter optimization.

| Reader | Correct / 120 | Macro F1 | P50 / P95 / P99 ms | Prompt tokens |
|---|---:|---:|---|---:|
| Frozen MiniLM + trained head | 62 | .5061 | Separate batched training run | — |
| MiniLM + rank-4 adapter | 64 | .5270 | Separate batched training run | — |
| SmolLM2 135M | 40 | .1677 | 46.5 / 78.6 / 96.0 | 8,757 |
| Qwen2.5 0.5B | 49 | .3494 | 114.6 / 191.4 / 215.2 | 8,341 |
| Qwen2.5 1.5B | 48 | .3990 | 186.8 / 319.3 / 376.8 | 8,341 |

The three GGUF models received the same zero-shot English prompt, a grammar restricted to A/B/C, greedy decoding and one output token per example. Each produced 120 output tokens. SmolLM2 selected A on 119 rows. The template and letter mapping can bias the results. This compares pipelines on the same inputs with unequal supervision. It does not rank the general capabilities of the base models.

The paired accuracy difference is +1.67 percentage points. Resampling the same test indices for both models gives a 95% percentile interval from −5.83 to +9.17 points, using 2,500 draws with seed 307. It crosses zero and does not account for correlation within claim families. Multiple seeds and new human labels are needed. The adapter got 17 of 40 supporting examples correct. A high score is not a calibrated probability.

## 3. Tool routing and draft verification

A predetermined subset selects one of five variations and four scenario types per family, rotating the scenario indices across families. Both designs use the same 40 packets. These overlap the policy checks. Results describe stress testing on those fixtures.

The language model picks a read-only billing, fulfillment or access lookup. The simulator knows the relevant source for each case type. On a miss, it tells the model to retry and removes that tool. A third attempt has only one possible choice. The controller never permits a payment. The verifier uses a separate set comparison over the same scope function. Shared bugs remain possible. Unit tests additionally compare submitted drafts to the fixture oracle.

| Qwen2.5 0.5B draft context | Accepted | Unsupported ID or invalid slot | Input / output tokens | P50 / P95 / P99 ms |
|---|---:|---:|---|---|
| Raw packet | 3/40 | 32 | 9,598 / 115 | 1,275 / 2,834 / 3,094 |
| Dense top two | 3/40 | 31 | 6,497 / 111 | 617 / 1,191 / 1,200 |
| Graph filtered | 4/40 | 24 | 5,471 / 110 | 1,228 / 2,460 / 2,737 |

The 0.5B model produces a compact status and up to two context indices. Invalid positions, invented citations, missing or repeated IDs and contradictory conclusions fail the check. The unsupported count includes a malformed zero index. It is not a general hallucination score. The router succeeded first on 20/40, using 68 lookups. This table excludes routing. The context order was fixed and timing can reflect prefix reuse.

In the second design, Qwen2.5 1.5B sees normalized directions, link status and examples. Its only generation task after routing is selecting the finding. Software attaches the decisive IDs. The verifier passed 30/40 and withheld ten. First-tool accuracy was 20/40 with 72 total lookups. Combined model calls used 7,636 input and 112 output tokens, with P50/P95/P99 summed generation times of 2,327/2,694/4,395 ms per case. Both the task and model changed. Attribution to one design change would require a controlled follow-up. The deterministic policy remains the reference.

All timing figures are one local CPU run using llama-cpp-python 0.3.2. They exclude loading weights and UI rendering. Tail estimates are noisy. Prompt token counts are logical token totals and can include reused context. No hosted inference calls incurred fees. Local compute, energy and elapsed time still have costs.

## 4. Search and payment replay

The search experiment reuses the 20 fictional questions in `search_cases.py`. One unrelated account is excluded before ranking the remaining 15 passages. Exactly one target is designated per query. BM25 ranks nine targets first, MiniLM 19 and reciprocal rank fusion 12. At rank three the counts are 12, 20 and 17. Dense retrieval is the displayed default based on this small comparison. Search relevance can be high even when the nearest note cannot establish a claim. Only record linkage determines scope.

`ledger.js` separately models a fixed-price invoice in integer cents. It deduplicates by message and operation ID, checks linked credits and blocks inconsistent IDs, mismatched currencies and excessive credits. The 19 assertions in `test_ledger.cjs` are engineering checks. The replay assumes trusted inputs and does not implement a real processor, exchange rates, multi-invoice reconciliation or chargeback policy.
