# ParcelProof 2.0 | What changes the answer?

## 1. Independent banking intent task

The [BANKING77 corpus](https://github.com/PolyAI-LDN/task-specific-datasets/tree/master/banking_data) by Casanueva, Temčinas, Gerz, Henderson and Vulić accompanies [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807). The original data is [CC BY 4.0](https://github.com/PolyAI-LDN/task-specific-datasets/blob/master/LICENSE). This repository distributes learned head weights and aggregate results. The script fetches and verifies the original CSVs separately.

The training script dropped 7 of 10,003 training records matching lowercased, whitespace-normalized test questions. It retained all 3,080 original test questions. No test labels entered optimization. One run, seed 81. No hyperparameter search or model selection on a validation set.

| Frozen MiniLM representation | Accuracy | Macro F1 | Top 3 |
|---|---:|---:|---:|
| Nearest centroid | 84.87% | 84.68% | 95.00% |
| PyTorch MLP | 91.88% | 91.86% | 98.21% |

The improvement was 7.18 percentage points of macro F1 on this split. Hidden width 192, dropout 0.2, batch size 128, AdamW learning rate 0.003 and 18 epochs. The most frequent MLP confusion included five pending transfers classified as transfers not received. This is a benchmark for routing banking questions. It has no direct shipping label. During a live test a missing monitor produced a bank-card prediction. An explicit shipping keyword check now bypasses the model for familiar parcel terms. The reported metric excludes this guard. Novel wording can still bypass it.

## 2. Evidence verification and ranking

The joint encoder consumes a question and note separated by a special token. A separate MLP maps the frozen sentence representation through 64 hidden units to 3 logits. AdamW at 0.004 ran for 14 epochs with dropout 0.1 and batches of 96. Training used 1,800 groups of three notes. Evaluation used 600 new groups with different products, prefixes and 15 unseen phrases. The 1,800 test rows are highly correlated.

| Gold / predicted | Support | Contradiction | Insufficient |
|---|---:|---:|---:|
| Support | 261 | 53 | 286 |
| Contradiction | 173 | 322 | 105 |
| Insufficient | 128 | 49 | 423 |

The head ranked the supporting note first in 61% of three-way groups. MRR was 0.7922. Three-way macro F1 was 55.88%. The training loss fell to 0.0048. This is consistent with memorization. A return-to-origin note sometimes ranked as support. Consequently this model is an advisory diagnostic only. It is not a trained universal NLI model. Review raw examples in pair_results.json.

## 3. Graph ablation

The separate Node simulator samples 1–4 parcel outcomes first, then writes noisy scans including foreign merchants, duplicates, return chains and future events. Every order has an unrelated accessory. Exact match requires status and every reference ID. Seed 90321, 600 simulated orders.

| Workflow | Status | Exact | False support / 511 non-supported |
|---|---:|---:|---:|
| Entire order | 296 | 0 | 31 |
| Active line, no corrections | 474 | 292 | 0 |
| Active line with corrections | 600 | 600 | 0 |

The intentionally weak order baseline always cites extra records. The cleaner comparison adds only correction handling. This test assumes one unit per parcel, strictly increasing correction days, correct active manifests and complete event feeds. The full score reflects matching simulation rules. The Wilson intervals in challenge.json describe Monte Carlo variation conditional on that generator; they do not estimate real-world uncertainty. Timings cover local graph execution only.

## 4. Method reproduction

We reimplemented Equation 1 from Cormack, Clarke and Büttcher, [Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf), SIGIR 2009. For each document sum 1/(k + rank) across rankings, with ranks starting at 1. The script uses BM25 and MiniLM ranks and breaks ties by document ID.

| Ranking | Intended record first / 20 | MRR |
|---|---:|---:|
| BM25 | 9 | 0.5621 |
| Dense | 19 | 0.9667 |
| RRF k=1 | 11 | 0.7583 |
| RRF k=10 | 10 | 0.7042 |
| RRF k=60 | 10 | 0.6892 |

The method did not outperform dense retrieval here. This is a transfer experiment on the project's 20 questions, not a reproduction of the paper's TREC scores. The original Document lab uses a different rank offset and tie policy.

## Limits and next experiment

The banking task provides an external benchmark. The shipment experiments do not have independently adjudicated merchant records. The analyst notes, playbook and synthetic cases are fictional. Obtain separately annotated documents and split by merchant and time before claiming business impact. Compare wall time and unsupported decisions on identical examples with a common budget. No production cost savings are estimated.
