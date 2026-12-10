# LexGuard 4.0 — Intelligence Lab

LexGuard 4.0 is an upgrade of the supplied LexGuard 3.0 source. It retains the FastAPI backend, TF-IDF baseline, optional local DeBERTa NLI pipeline, bearer-token authentication, rate limits, SQLite metadata-only audit log, fixed-host Wikipedia retrieval, quote verification, Docker configuration, and GitHub Actions checks.

## What changed

- Replaced the 3.0 dashboard with a responsive, keyboard-accessible Apple-inspired interface. It offers separate language, evidence, quotation, and performance views, a light theme, reduced-motion support, and responsive score bars.
- Language results show exact rule-engine phrase spans returned by the backend. API text is rendered as text nodes, not injected HTML. Model scores are labelled as uncalibrated outputs.
- Claim and evidence are separate fields, each validated against the backend limits. Wikipedia search and quote verification each require explicit consent.
- Quote verification is connected to the existing `/api/verify` route. It checks the supplied quote against the current Wikipedia lead extract for the selected page ID and reports the article revision, retrieval time, and extract hash. A match does not establish truth; absence from the lead does not establish fabrication.
- Wikipedia retrieval keeps the fixed Wikimedia hosts and does not accept arbitrary URLs. It uses the previously verified descriptive User-Agent, JSON Accept header, 30-second timeout, no redirects, and a bounded 5-minute/128-query in-memory cache.
- DeBERTa model and tokenizer remain cached in the existing one-entry `lru_cache`. Runtime telemetry now reports counts, mean, p50, p95, and maximum latency from up to 5,000 recent operation records.
- The portfolio case study reflects the updated UI and its real limitations. No live deployment or remote portfolio update is claimed.

## Windows setup

Use Python 3.12 as in the supplied project instructions. The original project ZIP and this package are separate; keep the original folder as a rollback copy.

### Fresh local setup

Extract this ZIP into a new folder, then in PowerShell:

```powershell
cd "C:\Users\HP\Downloads\lexguard4-complete"
py -3.12 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements-dev.txt
$env:LEXGUARD_TOKEN = ([guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'))
.\.venv\Scripts\python.exe -m uvicorn app.main:app --host 127.0.0.1 --port 7860 --no-proxy-headers --no-access-log
```

Copy the token from that PowerShell session into the dashboard. Do not publish or screenshot it.

### Reuse your existing Windows environment and model

The source ZIP does not include `.venv` or model weights. To reuse the working LexGuard 3.0 environment, leave the original project intact and run the new source with its Python executable. In a new PowerShell window:

```powershell
cd "C:\Users\HP\Downloads\lexguard4-complete"
$env:LEXGUARD_DB = (Join-Path (Get-Location) 'lexguard.sqlite3')
$env:LEXGUARD_TOKEN = ([guid]::NewGuid().ToString('N') + [guid]::NewGuid().ToString('N'))
$env:ENABLE_TRANSFORMER = '1'
$env:MODEL_PATH = 'C:\Users\HP\Downloads\lexguard-v3-complete\models\deberta'
$env:MODEL_REVISION = '6f5cf0a2b59cabb106aca4c287eed12e357e90eb'
& 'C:\Users\HP\Downloads\lexguard-v3-complete\.venv\Scripts\python.exe' -m uvicorn app.main:app --app-dir . --host 127.0.0.1 --port 7860 --no-proxy-headers --no-access-log
```

Use the old paths only if those folders exist and the model snapshot is the revision shown. The project still supports baseline mode without a model: set `ENABLE_TRANSFORMER='0'` and omit the model variables. Do not install packages into or move the existing venv. If the old venv lacks a package required by this source, install only the missing requirements into it after reviewing the pip changes:

```powershell
& 'C:\Users\HP\Downloads\lexguard-v3-complete\.venv\Scripts\python.exe' -m pip install -r requirements-dev.txt
```

The new checkout uses its own `lexguard.sqlite3` when `LEXGUARD_DB` is set as above, so the old audit database is not shared. Do not run both servers on the same port; stop the old server with Ctrl+C first. Open `http://127.0.0.1:7860` and hard-refresh with Ctrl+F5.

## Optional DeBERTa model

The model is local-only at inference and remains loaded through the existing cached pipeline. If the model is not already downloaded, install `requirements-model.txt` in the chosen venv and download the official repository snapshot as described in the original project guide. Review its model card and license. CPU inference can be slow. No model inference time or accuracy is asserted here.

## Verification and reproducible evaluation

Run the tests:

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

Run the reproducible, bundled synthetic language benchmark:

```powershell
.\.venv\Scripts\python.exe -m research.evaluate
```

That command records a real local run into `research/results.json`, including timestamp, dataset hash, Python version, timing, confusion matrix, and classification metrics. It measures agreement on 24 hand-authored synthetic examples only; these are not independent, representative, real-world, factuality, or evidence-relation results. `research/DATASET.md` documents the limitations. No results are claimed until the command is run on the user's environment. Do not use this dataset to claim general accuracy.

The evidence NLI endpoint has no independent labelled entailment/contradiction/neutral benchmark in the supplied project. The benchmark runner does not invent one. Create and document an independently labelled dataset before reporting evidence-comparison performance.

## GitHub-based deployment

The included GitHub Actions workflow runs tests, the synthetic benchmark, and a Docker build on pushes and pull requests. Those checks validate the source; they do not deploy it. To deploy, connect a new or authorized private GitHub repository to a hosting service that supports Docker, then configure deployment from the intended protected branch. Store `LEXGUARD_TOKEN` as a hosting secret, use TLS, keep `PUBLIC_DEMO=0`, and provision a durable SQLite volume or managed database if retaining metadata is needed. Do not commit `.venv`, `models/deberta`, tokens, `.env` files, or SQLite databases. Keep the transformer disabled on small hosts unless memory and model storage are explicitly provisioned. Verify the live health endpoint and authenticated UI after deployment. The service rate limit is per process and is not a substitute for a managed edge limit or production security review.

No repository, hosting service, deployment, or remote portfolio was changed by preparing this ZIP. Do not add a public URL to the portfolio until a real deployment has been tested.

## Portfolio

`portfolio/` is the included static portfolio source. `portfolio/lexguard/` remains a standalone browser-only v2 demonstration; GitHub Pages cannot run this FastAPI application. The case study describes LexGuard 4.0 without a fabricated live demo URL. If publishing your portfolio, review and upload it separately to the intended repository.

## Limits

LexGuard is an experimental research prototype, not a fact checker or security certification. The language models may be wrong; the lexical dataset is synthetic; Wikipedia search excerpts and lead extracts are limited evidence; quote presence does not authenticate a speaker or establish truth. The existing authentication/rate limiting is single-process prototype protection, not a full production identity system.
