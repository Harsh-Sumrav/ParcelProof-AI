# ParcelProof AI 3.0

**[Open the interactive casebook](https://harsh-sumrav.github.io/ParcelProof-AI/) · [Read the experiment report](EXPERIMENTS.md) · [Inspect the SQL](analysis.sql)**

A buyer reports a missing parcel. One courier record shows a handover. Another says the driver left with the goods. Which records were valid when the complaint was filed? What would the reviewer need to ask for next?

ParcelProof is a local research prototype for payment dispute review. It separates the evidence that can be cited from what a language model thinks a note means. Every outcome goes to a human. All included cases are fictional.

## A two-minute tour

1. Open `index.html` in a browser. Under **Missing parcel**, switch from day 12 to day 8. Only E35 is decisive. Move to day 10 to bring E12 into scope. Compare the conflicting records with the excluded notes.
2. Reset the date. Select a response under **What would change this?** The hypothetical record is labelled SIM. Export the JSON to compare the simulation with the preserved original.
3. In **Missing refund**, inspect the two-request explanation. A record alone cannot fix an absent item mapping.
4. In **Ledger**, step through days 2, 4 and 6. A second notification for C1 does not add a debit. A different capture C2 does. A later credit offsets the excess while retaining the transaction history.
5. Open **Model lab** and inspect the incorrect predictions, then **Evaluation** for the evidence ablations. The casebook includes a link to a standalone copy of the earlier shipment demo.

The offline casebook contains nine precomputed dates for each of ten cases and recorded model traces. The ledger processes editable events directly in JavaScript. The local server adds fresh model inference and document retrieval. No Gemini key, sign-in or paid API is required.

## Measured findings

| Question | Observation | Scope |
|---|---|---|
| What did correction handling add? | 400 → 600 exact findings with complete citations | 600 designed rule checks |
| Does the low-rank update help? | Macro F1 0.506 → 0.527, paired accuracy interval crosses zero | 120 held-out English notes |
| Can the agent draft a consistent finding? | 30 of 40 drafts passed, 10 withheld | Preclassified facts with programmatic citations |
| Which method ranked passages best? | MiniLM ranked the target first 19 of 20 times | 15 scoped fictional documents, fixed queries |

The experiments cover different tasks. The synthetic rule pass rate cannot estimate deployment accuracy. The smaller agent that generated its own citations passed only 4 of 40 checks with graph context. See [methods and limitations](EXPERIMENTS.md).

## Run locally

On the original Windows workspace, double-click `Start-Local.cmd`. Wait for **Local models ready**. The server binds to a random loopback port. Closing its terminal stops the service. On another computer, use Python 3.12 and a virtual environment.

```powershell
python -m venv .venv
.venv\Scripts\python.exe -m pip install -r requirements.txt
.venv\Scripts\python.exe fetch_models.py reader
.venv\Scripts\python.exe serve.py
```

The offline archive includes the MiniLM weights. The provisioner checks existing files and only downloads missing checkpoints when run explicitly. For optional Qwen inference, install `requirements-agent.txt` with a compatible CPU build of llama-cpp-python 0.3.2 and run `python fetch_models.py agent`. A source installation may require a C++ compiler. The Windows launcher also detects the original local model cache. The large GGUF files remain outside the archive. Set `PP3_GGUF` to the directory containing `model.gguf` to reuse it.

**Model lab** accepts fictional notes and one UTF-8 TXT, Markdown or text PDF at a time. Limits include 2 MB, 20 PDF pages and 128 passages. Image-only pages need prior transcription. Search stays in process, returns quoted passages and never changes the case graph. Use trusted test documents. This loopback prototype has no document malware scanner or multi-user isolation.

## Architecture

```text
Packet → transaction / item / source links → eligible, time-valid facts
   │                                          ├─ deterministic finding + full citation set
   │                                          ├─ hypothetical request search on cloned inputs
   │                                          └─ Qwen draft → verifier → pass or withhold
   └─ MiniLM note predictions → advisory display only

Editable events → operation deduplication → capture and linked credit totals
Local document → overlapping passages → dense / BM25 / rank fusion → quoted text
```

- `review.py` handles links, corrections, conflicting evidence, output verification and request simulations. `fixtures.py` constructs test packets with expected labels.
- `encoder.py` and `onnx_weights.py` implement the pinned MiniLM forward pass. `learn.py` fits the classifier and last-layer adapter. `compare.py` measures three quantized local language models.
- `agent.py` and `bound.py` implement two agent designs. `passages.py` powers search. `ledger.js` is a separate single-invoice event processor.
- `evaluate.py` creates `audit.sqlite` and `results.json`. `analysis.sql` contains example queries. `build.py` assembles the standalone browser file. `serve.py` exposes only local, bounded operations.
- `classic/` contains the previous browser experience, walkthrough and historical methods. Its experiment results belong to 2.0. The separate original 2.0 project retains its own API and optional OCR pipeline.

## Reproduce

Use the activated environment with the project directory as the working directory. Existing experiment artifacts allow tests and a rebuild without running any LLM.

```text
python -m unittest -v
node test_ledger.cjs
python build.py
```

For browser checks, install Playwright Core in a separate development environment with Chrome available. Run `node ui_check.cjs` for the offline page or `node ui_check.cjs http://127.0.0.1:PORT/` against a running server with the agent installed. The test blocks requests outside local files and loopback.

To regenerate all experiments, install the optional agent dependencies and run the following in order. These commands replace generated reports in the working copy.

```text
python fetch_models.py study
python learn.py
python compare.py
python evaluate.py
python passages.py
python agent.py
python bound.py
python build.py
python -m unittest -v
node test_ledger.cjs
```

Checkpoint locations and SHA-256 pins are in `fetch_models.py` and `compare.py`. The model sources are Xenova/all-MiniLM-L6-v2, bartowski/SmolLM2-135M-Instruct-GGUF and Qwen/Qwen2.5-0.5B-Instruct-GGUF and Qwen2.5-1.5B-Instruct-GGUF. Review upstream model terms before redistributing any checkpoint. The application performs no automatic downloads.
