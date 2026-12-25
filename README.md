# ParcelProof | Evidence review for split shipments

A buyer disputes a monitor. The order includes a signed charger receipt. The carrier first marks the monitor delivered, then retracts the scan. Which evidence should the analyst cite at each point in time?

**[Explore the dashboard](https://harsh-sumrav.github.io/ParcelProof-AI/) · [Research report](RESEARCH.md) · [Gemini results](gemini_results.json)**

ParcelProof connects a disputed order line to active parcels, checks carrier corrections and verifies model citations before showing evidence to a human reviewer. All examples are fictional. This is a portfolio project for analyst decision support. It cannot authorize refunds, submit evidence or access a payment system.

| Experiment | Result | Scope |
| --- | --- | --- |
| Gemini 3.1 Flash-Lite | 15/16 exact status and citation sets | First pass on prefiltered cases |
| MiniLM retrieval | 19/20 top-ranked answers | Handwritten query set |
| Carrier corrections | 450 → 480 exact cases | 16 synthetic scenarios × 30 variants |

Open index.html in a desktop browser for the offline demo. No account or installation is needed. The hosted dashboard replays recorded examples. New PDF searches and model runs require the local tools. The optional workflow in ci/tests.yml is a template. Run tests locally with `python -m unittest -v`.

Read the [research report](RESEARCH.md) for the ablation, corruption study and separate text benchmark. The [recorded Gemini run](gemini_results.json) matched 15 of 16 synthetic cases on the first pass. Open Evaluation lab and select PP-8434 to inspect the one disagreement. The dashboard already includes these results. No API key is required to view them.

## Document lab and cloud benchmark

The standalone dashboard includes recorded results. For private PDF or plain-text search, install optional packages with `python -m pip install -r requirements.txt`, then run `python search.py` and `python serve.py`. On the original Windows workspace, Start-Documents.cmd uses the preinstalled packages. Visit http://127.0.0.1:8765/ and choose Document lab. Use trusted, fictional files only. Scans without a text layer need OCR. Temporary uploads are deleted after extraction. The model download is the only network dependency of local search. Model source [Xenova MiniLM ONNX](https://huggingface.co/Xenova/all-MiniLM-L6-v2).

For CLI search use `python search.py --file receipt.pdf --query "reversed delivery"`. Each file is a separate index. For the recorded citation experiment run `python ground.py model.gguf` after installing the Qwen dependencies, followed by `python build.py`. The text benchmark is separate from the order graph. Imported files never alter case evidence.

Run `python gemini.py` or double-click Run-Gemini.cmd only with an AI Studio free-tier project without paid billing. The script cannot verify account billing. It prompts for confirmation and reads a hidden key or GEMINI_API_KEY. It sends only 16 fixed synthetic examples, checks IDs and status, then sends mismatches for one additional critique. No external files, browser notes or user-entered query text are included. Failure leaves previous results unchanged. API usage depends on Google quota and data terms. Never commit a key.

## Ninety-second walkthrough

1. Select **Receipt corrected** (PP-8426). Change the cutoff to day 8 and click Replay investigation. The carrier record supports delivery. Show why the charger receipt is excluded.
2. Replay at day 10. The original scan is superseded and the return event becomes the citation. Turn on Cited only. Export a JSON record including your analyst note.
3. Select Partial quantity. One delivered parcel cannot prove two units arrived. Then show Unlinked tracking, which withholds a receipt lacking an active line link.
4. Open Evaluation lab. Compare line graph with and without corrections. Inspect a model disagreement and explain why the model response is held.

Offline replay uses 192 precomputed snapshots (16 × 12 days). Model responses in this view are recorded at day 10. Notes use browser storage by order, not by day. Save before navigating. A browser may restrict persistence for local files.

## Architecture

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

Python 3.12. No dependencies required for the offline dashboard, server, tests or deterministic benchmark.

    python -m unittest -v
    python build.py
    python serve.py

Visit http://127.0.0.1:8765/ for live SQL replay. Stop with Ctrl+C. The server binds only to loopback and handles one request at a time. Use only the included synthetic cases. Running build.py rewrites metrics.json and index.html, reusing any recorded model_runs.json. If you change fixtures or prompts, regenerate model runs as well.

### Optional local inference

Use a clean Python 3.12 virtual environment. On Windows x64 this project was tested with the CPU wheel below. The model weighs roughly 1.12 GB and is excluded from this archive.

    python -m pip install llama-cpp-python==0.3.2 --only-binary=llama-cpp-python --extra-index-url https://abetlen.github.io/llama-cpp-python/whl/cpu
    python download_model.py
    python build.py --model model.gguf
    python serve.py --model model.gguf

The first three steps prepare the model and rebuild the saved examples. The final command executes two real model calls on each replay. No API key is needed. The local model uses 6 CPU threads, a 2048-token context, greedy decoding and JSON grammar. Inference duration excludes model loading. Replays use the same prompts but time and output can vary by environment.

Model source [Qwen2.5-1.5B-Instruct-GGUF](https://huggingface.co/Qwen/Qwen2.5-1.5B-Instruct-GGUF). Check the upstream terms before redistribution.

## What the benchmark measures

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
