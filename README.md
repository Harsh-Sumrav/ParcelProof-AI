# ParcelProof AI 2.0

**[Run a live case](https://harsh-sumrav.github.io/ParcelProof-AI/) · [45-second walkthrough](https://harsh-sumrav.github.io/ParcelProof-AI/walkthrough.mp4) · [Experiments](EXPERIMENTS.md)**

A buyer received a charger but disputes a monitor. One tracking record belongs to the charger, another to a retired shipment. A carrier withdraws the replacement's delivery scan three days later. Which record is still valid?

Select **Guided demo**. Watch the answer change as you advance the cutoff or assign a parcel to two order lines. Click a scan, inspect the trace, edit the JSON packet or export a review record. The graph recomputes in your browser. All shipment examples are fictional. No funds or real disputes are handled.

| Question | Measured result | Scope |
|---|---|---|
| Does a trained intent head beat a centroid? | 91.86% vs 84.68% macro F1 | 3,080 held-out BANKING77 queries |
| Do correction chains change evidence? | 292 → 600 exact status and ID sets | 600 simulated orders |
| Does the text reader generalize? | 55.88% macro F1 | 1,800 synthetic notes, only 15 unseen phrases |
| Can Gemini copy the right evidence? | 15/16 first-pass matches | Original structured benchmark |

[See raw model errors](pair_results.json) and the [corruption study](RESEARCH.md). The rule engine controls evidence eligibility. The model cannot approve a claim. The public app computes graph paths locally and shows recorded model experiments. The local API adds live model inference and document uploads.

## Design

```mermaid
flowchart LR
  A[Complaint] --> B[Intake router]
  C[Order and carrier records] --> D[Scoped graph traversal]
  D --> E{Correction or ambiguity?}
  E -->|Yes| F[Reconcile and flag]
  E -->|No| G[Validate evidence set]
  F --> G
  G --> H[Optional Qwen tool audit]
  H --> I[Human review]
  G --> I
  B --> I
  J[Local PDF or text] --> K[OCR and retrieval]
  K --> L[Advisory evidence reader]
  L --> I
```

- **Browser** — investigate.js is shared by the live UI and Node simulator. The workflow branches on missing links, shared parcels, retractions and contradictions. Its specialist stages are deterministic. It represents one unit per parcel and does not implement a carrier event store.
- **API** — api.py runs intake and graph analysis concurrently. A local Qwen planner can choose one of three read-only audit tools before a separate structured generation step. The verifier checks the full cited ID set. This is bounded orchestration, not independent autonomous agents.
- **ML** — banking.py and pairs.py train PyTorch heads on frozen MiniLM representations. NumPy runs the exported heads without installing PyTorch. The classifier covers banking intents, so an explicit heuristic bypasses obvious shipping queries. PDFs do not change graph state.
- **Related case exploration** — connections.py uses NetworkX to follow typed links up to four edges, excluding foreign and future records and high-degree devices. The UI shows a separate static C1 snapshot. A shared identifier is never proof of fraud.

## Local setup

Use Python 3.12, Node.js 20+ and a clean environment. From the repository root run

```sh
python -m pip install -r requirements.txt
python -m unittest -v
node simulation.cjs
python fusion.py
python build.py
python api.py
```

Open http://127.0.0.1:8765/ or http://127.0.0.1:8765/docs for the API. The first inference fetches checksum-verified MiniLM weights. Set PP_GGUF to the absolute path of your Qwen GGUF before starting api.py for the optional audit. The legacy serve.py supports the older replay only. OCR dependencies are in requirements-ocr.txt. Use trusted synthetic documents and at most five image-only pages. Numeric results from OCR need manual review.

Docker alternative (recipe supplied, not tested in this environment): `docker build -t parcelproof .` then `docker run --rm -p 127.0.0.1:8765:8765 parcelproof`. The container covers base inference. Qwen and OCR are optional. The API is a local demo without production authentication.

## Reproduce the training

Install a CPU build of PyTorch (tested with 2.16.0+cpu). Run the following from the project root. The scripts replace the corresponding local result files and model heads.

```sh
python banking.py
python pairs.py
python build.py
```

Data and embeddings are cached under .models. Each experiment records its losses, confusion summaries and held-out metrics in JSON. Seeds, splits and limitations are in [EXPERIMENTS.md](EXPERIMENTS.md). The included ci/tests.yml is an inactive Actions template. Tests were run locally.

**Data credits.** [BANKING77](https://github.com/PolyAI-LDN/task-specific-datasets) by Casanueva et al., [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). The intake head uses a deduplicated training split. No raw customer records are bundled. See [Efficient Intent Detection with Dual Sentence Encoders](https://arxiv.org/abs/2003.04807). The rank-fusion transfer study implements [Cormack et al. (2009)](https://cormack.uwaterloo.ca/cormack/cormacksigir09-rrf.pdf).

## Document lab and cloud benchmark

The standalone dashboard includes recorded results. For private PDF or plain-text search, install optional packages with `python -m pip install -r requirements.txt`, then run `python search.py` and `python api.py`. On the original Windows workspace, Start-Documents.cmd uses the preinstalled packages. Visit http://127.0.0.1:8765/ and choose Document lab. Use trusted, fictional files only. Scans without a text layer need OCR. Temporary uploads are deleted after extraction. The model download is the only network dependency of local search. Model source [Xenova MiniLM ONNX](https://huggingface.co/Xenova/all-MiniLM-L6-v2).

For CLI search use `python search.py --file receipt.pdf --query "reversed delivery"`. Each file is a separate index. For the recorded citation experiment run `python ground.py model.gguf` after installing the Qwen dependencies, followed by `python build.py`. The text benchmark is separate from the order graph. Imported files never alter case evidence.

Run `python gemini.py` or double-click Run-Gemini.cmd only with an AI Studio free-tier project without paid billing. The script cannot verify account billing. It prompts for confirmation and reads a hidden key or GEMINI_API_KEY. It sends only 16 fixed synthetic examples, checks IDs and status, then sends mismatches for one additional critique. No external files, browser notes or user-entered query text are included. Failure leaves previous results unchanged. API usage depends on Google quota and data terms. Never commit a key.

## Ninety-second walkthrough

1. Open Investigations and select **Receipt corrected** (PP-8426). Change the cutoff to day 8 and click Replay investigation. The carrier record supports delivery. Show why the charger receipt is excluded.
2. Replay at day 10. The original scan is superseded and the return event becomes the citation. Turn on Cited only. Export a JSON record including your analyst note.
3. Select Partial quantity. One delivered parcel cannot prove two units arrived. Then show Unlinked tracking, which withholds a receipt lacking an active line link.
4. Open Evaluation lab. Compare line graph with and without corrections. Inspect a model disagreement and explain why the model response is held.

Offline replay uses 192 precomputed snapshots (16 × 12 days). Model responses in this view are recorded at day 10. Notes use browser storage by order, not by day. Save before navigating. A browser may restrict persistence for local files.

## Original 1.0 benchmark architecture

    Synthetic order + fixed merchant
         |-- manifest tool: line -> active parcels -> quantities
         |-- scans tool: cutoff, source, verification, destination
         v
    SQLite graph traversal -> correction edges -> deduplication
         |-- deterministic evidence state + reference set
         |-- local Qwen reader over filtered carrier rows
         v
    exact status and citation validator -> mismatch held for review
         v
    analyst ledger, notes, JSON export

The planner selects the order of two required read-only lookups. Invalid choices fall back to manifest first. Both tool calls are mandatory and use host-bound parameters. This deliberately bounded planner cannot change SQL or choose other tools. Its order has no expected accuracy advantage. The second call produces structured JSON. The validator checks the exact citation set including duplicates. The UI shows the rule state even if the reader disagrees. A match is not proof that delivery occurred.

The graph uses relational keys rather than a separate graph database. The system retrieves structured evidence for generation. The follow-up suggestion is a fixed fictional playbook. It does not infer actual payment-network policies. The source and verified fields are trusted simulator inputs, not cryptographic verification. Replacement manifests are fixed snapshots; cutoff replay changes scan visibility only.

## Run and reproduce

Use Python 3.12 and Node.js 20+ with the packages in requirements.txt. The standalone browser demo needs no installation.

    python -m unittest -v
    python build.py
    python api.py

Visit http://127.0.0.1:8765/ for live SQL replay. Stop with Ctrl+C. The server binds only to loopback and handles one request at a time. Use only the included synthetic cases. Running build.py rewrites metrics.json and index.html, reusing any recorded model_runs.json. If you change fixtures or prompts, regenerate model runs as well.

### Optional local inference

Use a clean Python 3.12 virtual environment. On Windows x64 this project was tested with the CPU wheel below. The model weighs roughly 1.12 GB and is excluded from this archive.

    python -m pip install llama-cpp-python==0.3.2 --only-binary=llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
    python download_model.py
    python build.py --model model.gguf
    python serve.py --model model.gguf

The first three steps prepare the model and rebuild the saved examples. The final command executes two real model calls on each replay. No API key is needed. The local model uses 6 CPU threads, a 2048-token context, greedy decoding and JSON grammar. Inference duration excludes model loading. Replays use the same prompts but time and output can vary by environment.

Model source [Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). Check the upstream terms before redistribution.

## Original benchmark scope

480 fixtures, seed 81. Sixteen manually labeled scenarios are instantiated 30 times with varying IDs, products, claims and receipt language. Labels and citation positions are set in the generator and never passed to the reader. These are correlated variants, not 480 independent real disputes. No training is performed.

| Retrieval | Exact status + IDs | Correct status | False support |
| --- | ---: | ---: | ---: |
| BM25 top two | 30 | 154 | 296 |
| Whole order | 60 | 210 | 180 |
| Active line without corrections | 450 | 450 | 0 |
| Active line with corrections | 480 | 480 | 0 |

False support counts cases labeled supported when the expected state differs. BM25 ranks the order's events using item name, delivered and signed before source filtering. Every fixture includes a distracting accessory receipt, deliberately stressing order-level retrieval. The correction ablation is the most informative comparison. It changes only one feature and fixes all 30 reversal cases. P95 covers warm local SQL and rules, not the LLM, browser or network.

The local reader runs on one representative per family. It sees previously filtered evidence, so its agreement measures structured classification and citation copying, not independent retrieval. Inspect model_runs.json for predictions, timing, token use, fallback choice and model digest. No claims about external validity or production performance.

## Local model experiment

| Workflow | Exact matches | Tokens | Mean wall time per case |
| --- | ---: | ---: | ---: |
| Planner + JSON reader | 5/16 | 4411 | 11.36 s |
| Fixed tools + worked examples and alias IDs | 6/16 | 3281 | 1.94 s |

The first workflow matched only the five missing-evidence cases. The second trades flexible ordering for predictable retrieval and reuses a common prompt prefix. It includes examples of expected output, uses letters for event IDs and normalizes carrier codes. It was developed on the same scenarios and is a diagnostic, not independent validation. Neither reader is reliable enough to replace the rules. The dashboard case view uses the first workflow. The lab shows both. Compare on the same machine with `python compare.py model.gguf` followed by `python build.py`. Rebuilding without weights reuses both stored runs.

## Stress test and failure analysis

Run `python stress.py` to replay six conditions against unchanged original labels. Each condition includes all 480 cases. Assigning the accessory parcel to a second line on single-link orders produced 270 false support cases without the shared-parcel check. With the check, zero false supports remained in that condition, but 60 previously supported cases lost support. A combined shipment can be legitimate. A packing slip would help distinguish legitimate consolidation from a bad link.

Deleting correction events caused 30 false supports even with the guard. The system cannot detect missing upstream events from its own database. An independent carrier reconciliation feed would be required. Spoofing a buyer verification flag alone had no effect because the source check is separate.

## Practical limitations

A carrier might send chained corrections, malformed manifests or events arriving out of order. Current cases do not establish correctness for arbitrary sequences. Fixed carrier codes simplify the NLP problem. A delivery scan does not establish receipt by the right person. Independent annotated records and actual access controls would be needed before considering use outside this demo. Keep real customer data out of browser notes and exports.


