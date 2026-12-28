# TicketSense Standard Operating Procedure

## 1. Document Control

| Field | Value |
|---|---|
| Document title | TicketSense Development and Operations SOP |
| Document version | 1.0 (initial documentation release; not a software release number) |
| Date | 2026-12-28 |
| Purpose | Define safe setup, execution, testing, and maintenance of the TicketSense notebook demonstration |
| Scope | The checked-in TicketSense notebook, its local environment, mock data, and in-notebook API/test examples |
| Intended audience | Developers, notebook operators, reviewers, and technical evaluators |

This SOP does not authorize production customer-data processing. The repository contains no deployed service or connection to Kartly's systems. Any production use requires a separate security, privacy, architecture, and operational review.

## 2. Roles and Responsibilities

| Role | Responsibilities |
|---|---|
| Notebook operator | Protect credentials; select the intended Python environment; execute cells in order; record errors without including secrets or customer content |
| Developer | Maintain prompts, rules, tools, contracts, and tests; review changes; verify that mock behavior is not described as a live integration |
| Reviewer / support-policy owner | Review policy boundaries, classification errors, escalation behavior, and any proposed user-facing language |
| Security / privacy reviewer | Approve any real customer data or external model processing; review credentials, cache contents, logging, access controls, and provider terms |
| Human support operator | No actual operator integration is included. If an escalation result is used in a real workflow, a separately approved queue and owner must be established first. |

## 3. System Prerequisites

### 3.1 Runtime and Packages

1. Use Python 3.10 or later. The notebook uses Python 3.10+ syntax and its notebook metadata records Python 3.15.0. There is no tested-version matrix or explicit Python requirement in `requirements.txt`; the metadata is not a compatibility guarantee.
2. Install the package minimums listed in `requirements.txt`: `openai>=1.40`, `datasets>=2.20`, `fastapi[standard]>=0.110`, `httpx>=0.27`, `pydantic>=2.6`, and `python-dotenv>=1.0`.
3. Use a Jupyter-capable editor/runtime and select the virtual environment as its kernel. The notebook frontend/kernel package is not included in `requirements.txt`.
4. Provide internet access to download the Hugging Face dataset and contact the Groq API.

### 3.2 Groq and Configuration

1. Obtain a Groq API key and ensure the account can access `openai/gpt-oss-20b` and `openai/gpt-oss-120b`.
2. Set `GROQ_API_KEY` in a local `.env` file or in the notebook platform's secret store. Never display the value to confirm setup.
3. The default endpoint is `https://api.groq.com/openai/v1`. `GROQ_BASE_URL` is an optional override.
4. `TS_CACHE_DIR` optionally overrides the disk cache directory. Local non-Colab default is a system temporary directory; Colab behavior depends on its Drive/cache setting.

### 3.3 Hardware

1. CPU is sufficient for local notebook logic and mock data.
2. No local GPU or local language-model installation is required; inference runs on Groq.
3. Allocate enough memory for the downloaded dataset and notebook runtime. No numeric memory sizing is specified by the repository.

## 4. Initial Setup Procedure

### Pre-checks

1. Confirm that the current directory is the repository root and that `TicketSense_Capstone.ipynb`, `requirements.txt`, and `.env.example` are present.
2. Confirm that the working tree does not contain unrelated changes that could be overwritten. Do not clean or reset other people's changes.
3. Confirm that no production customer data will be used in this demonstration.

### Procedure

1. Clone the repository using the approved source URL:

   ```powershell
   git clone <repository-url> ticketsense
   Set-Location .\ticketsense
   ```

   Replace `<repository-url>` with the actual repository URL; it is not recorded in this checkout's project files.

2. Create and activate a virtual environment:

   ```powershell
   py -m venv .venv
   .\.venv\Scripts\Activate.ps1
   ```

   If activation is blocked, do not change machine policy solely for this task; use the interpreter directly as shown in step 3.

3. Upgrade pip and install dependencies:

   ```powershell
   python -m pip install --upgrade pip
   python -m pip install -r requirements.txt
   ```

   Or, without activation:

   ```powershell
   .\.venv\Scripts\python.exe -m pip install --upgrade pip
   .\.venv\Scripts\python.exe -m pip install -r requirements.txt
   ```

4. Create the local environment file:

   ```powershell
   Copy-Item .env.example .env
   ```

   Edit `.env` using a local editor; replace the placeholder with the key. Do not include the key in a command, transcript, screenshot, or commit.

5. In the notebook frontend, open `TicketSense_Capstone.ipynb`, select the `.venv` interpreter, and ensure the environment is the notebook kernel.

6. Confirm the key is present without displaying its content:

   ```powershell
   .\.venv\Scripts\python.exe -c "from dotenv import load_dotenv; import os; load_dotenv(); print('GROQ_API_KEY configured' if os.getenv('GROQ_API_KEY') else 'GROQ_API_KEY missing')"
   ```

7. Validate package imports and versions:

   ```powershell
   .\.venv\Scripts\python.exe -c "import openai, datasets, fastapi, httpx, pydantic, dotenv; print('required imports available')"
   ```

### Expected Result

1. Dependency installation completes without an error.
2. The key check prints `GROQ_API_KEY configured`, not the secret.
3. The import check prints `required imports available`.
4. The environment file remains ignored by Git.

### Post-checks

1. Run `git status --short` and verify `.env` is not listed as a staged or untracked file.
2. Do not use the project builder as the setup path. `build_notebook.py` expects an external reference notebook at `/mnt/user-data/uploads/ReferenceNotebookForTicketsense.ipynb`, which is not included in this repository.

## 5. Application Startup Procedure

Choose either the notebook workflow or the standalone FastAPI process below.

### Pre-checks

1. Complete Section 4.
2. Confirm that the selected notebook kernel is the environment where `requirements.txt` was installed.
3. Confirm internet and Groq account access. The first provider/model-list check makes an external call.
4. Review the current Groq quota and understand that running the workflow can consume tokens and incur cost.

### Procedure

#### FastAPI process

1. Activate the virtual environment and confirm dependencies are installed.
2. Confirm `.env` contains `GROQ_API_KEY` for ticket classification. `/healthz` does not require a model call.
3. Start the module-level app:

   ```powershell
   python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
   ```

4. In a separate terminal, check the service:

   ```powershell
   Invoke-RestMethod -Uri "http://127.0.0.1:8000/healthz"
   ```

   Expected result: `{"status":"ok"}`.

5. Submit a synthetic ticket:

   ```powershell
   Invoke-RestMethod -Method Post -Uri "http://127.0.0.1:8000/tickets" -ContentType "application/json" -Body '{"ticket_id":"demo","text":"Where is my order KRT-938487?"}'
   ```

6. Stop the server with `Ctrl+C`. Do not expose the listener beyond the intended local environment.

#### Notebook workflow

1. Open `TicketSense_Capstone.ipynb` and execute cells from top to bottom. Do not skip setup dependencies.
2. Execute setup cells 0.1 through 0.7 (notebook cells 3-13): package imports, client configuration, cache and usage helpers, mock policy/backend, and dataset load/splits.
3. In the client setup output, expect a non-secret confirmation such as `Groq API key found (not printed)` and model availability checks to complete.
4. Check the printed `cache:` line. For local non-Colab execution, the default is the system temp `ticketsense_cache` directory. `TS_CACHE_DIR` overrides it. In Colab, `SAVE_CACHE_TO_DRIVE=True` selects Google Drive; a Drive mount failure falls back to session-local `.cache`.
5. Run the baseline and dataset/prompt cells in order. Review the 20-row baseline, 30/60/30 DEV/TEST/POOL split checks, prompt comparisons, and `WINNER`.
6. Run agent cells in order. Use `reset_db()` before repeatable state-changing examples; the mock database is mutable in memory.
7. Run the async batch cells to exercise retry, timeout, and concurrency behavior. The notebook uses a semaphore with default concurrency 3 and retries up to three attempts for transient errors.
8. Run the FastAPI cell. It defines `make_app()` and exercises the routes with `TestClient`; it does not start Uvicorn or expose a network listener.
9. Run the assert-based test cell and final success summary. Review test output and provider usage before considering the run complete.

### Expected Result

1. Dataset cell reports the loaded row count and 20/32-ticket sample sets, followed by disjoint 30/60/30 evaluation splits.
2. Agent examples demonstrate order lookup and policy outcomes against mock records.
3. API tests report `5/5 tests passed` when setup and external happy-path call succeed.
4. The final summary reports evaluation criteria and usage measured in the current notebook session.

### Post-checks

1. Record whether model answers were cache hits or live calls; cached timings are not live latency.
2. Confirm that the final logs contain no customer ticket text or secret.
3. Confirm mock state is reset before any repeated state-dependent evaluation.

## 6. Ticket Processing SOP

The following describes the implemented demonstration path, not a production runbook for real orders.

1. **Receive:** The API model accepts `ticket_id` and non-empty ticket `text` of at most 2,000 characters. Extra JSON fields are forbidden.
2. **Validate input:** FastAPI/Pydantic rejects invalid input with HTTP `422` before the ticket handler executes. The custom validation handler issues a request ID and logs the endpoint path and validation-error count.
3. **Classify:** The classifier builds a versioned prompt, calls the selected Groq model, parses JSON, and validates `TicketLabel`. Deterministic intent rules may override a model label.
4. **Decide on routing:** If the label is not an agent intent, is `OTHER`, or has low confidence, the API returns `ESCALATE` with `needs_human=true`.
5. **Resolve supported intents:** Supported agent intents are `track_order`, `cancel_order`, `get_refund`, and `track_refund`. The implementation first uses a deterministic policy shortcut when a rule-based intent is inferred; otherwise it may use the JSON ReAct loop.
6. **Use tools:** Read order/policy observations and, for eligible mock cancellations, mutate only the working in-memory `DB`. The `ORDERS` baseline is retained for resetting and evaluation.
7. **Verify:** Check reply facts, successful cancellation/refund preconditions, action-intent consistency, and placeholders against tool observations.
8. **Escalate:** If model output, tools, policy, order lookup, or verification is insufficient, replace the answer with the fixed holding reply and mark `needs_human=true`.
9. **Return:** The API returns a `TicketOut` JSON body and `X-Request-ID`. Model/policy failures handled inside the pipeline generally return HTTP `200` with escalation; invalid request bodies return `422`.
10. **Manual intervention:** No live human queue or notification is connected. An operator must not assume that `needs_human=true` has created an assigned case.

## 7. API Operations

### 7.1 Health Check

1. In a notebook cell after `make_app()` is defined, create `client = TestClient(make_app())`.
2. Call `client.get("/healthz")`.
3. Confirm HTTP `200` and body `{"status": "ok"}`.
4. Interpret this only as an in-process route check; it does not verify Groq, credentials, data, or a deployed service.

### 7.2 Ticket Submission

1. Submit JSON with `ticket_id` and `text`; use no extra fields.
2. Keep `text` length between 1 and 2,000 characters.
3. Inspect the HTTP status, `X-Request-ID`, and JSON response. Do not expose ticket text in operational logs.
4. If `needs_human` is true, treat the case as requiring manual review; the prototype does not deliver it to a real queue.

### 7.3 Request and Response Contracts

1. `TicketIn` is a Pydantic model with required `ticket_id: str`, `text: str` constrained to length 1-2,000, and `extra="forbid"`.
2. `TicketOut` contains `request_id: str`, `intent: str`, `action: str`, `reply: str`, and `needs_human: bool`.
3. A valid request receives a short UUID-derived ID in the response body and `X-Request-ID` header.
4. Invalid request validation returns HTTP `422`; the custom response includes `request_id` and FastAPI-style `detail`.
5. FastAPI applies `response_model=TicketOut` to `POST /tickets`. There is no custom response-validation error handler; a response-contract failure should be treated as an application defect.
6. `GET /healthz` returns HTTP `200`; ordinary ticket handling and caught AI failures return `200` in the notebook's API implementation.
7. There is no `401`, `403`, API authentication, caller identity, rate-limit response, or production error contract implemented.

### 7.4 Request ID Tracking

1. Copy the `X-Request-ID` from the client response.
2. Match it against the JSON log line from the same notebook session.
3. Do not use this short ID as an access token, idempotency key, or globally unique distributed trace identifier.
4. API validation errors use a request ID generated by the validation handler; batch classification generates its own per-ticket request ID.

## 8. Testing Procedure

### 8.1 Unit / Function-Level Checks

1. Execute the notebook's structured-output examples and confirm valid `TicketLabel` values parse.
2. Confirm malformed JSON, unknown intent values, extra fields, and non-JSON prose are rejected. The `reasoning` field is explicitly removed before schema validation for the short-reasoning prompt.
3. Run tool demonstrations only against the mock database. Confirm unknown IDs and invalid state changes return tool errors rather than successful mutations.
4. Use `reset_db()` before and after stateful agent checks to avoid cross-test state contamination.

### 8.2 Classification Evaluation

1. Run the baseline on the 20-ticket `SAMPLE` and review errors rather than relying on its accuracy alone.
2. Run all three prompt variants on `DEV`; compare accuracy, invalid rate, token use, latency, estimated cost, and per-label recall.
3. Select the prompt according to the notebook's configured rule and record the selected version.
4. Evaluate both models on `TEST` only after prompt selection.
5. Treat saved output numbers as a snapshot. Re-run uncached tests to measure current provider behavior and avoid interpreting cached latency as live latency.

### 8.3 Agent Evaluation

1. Run the 32-ticket `AGENT_SET` against a reset mock DB.
2. Compare gold and final actions; inspect action accuracy, `wrong_facts`, and policy violations.
3. Confirm the reported `unverified_sent` and `policy_violations` are zero for that execution.
4. Do not extrapolate this small synthetic result to real-world accuracy or safety.

### 8.4 Failure Simulation

1. Use `garbage_llm` to simulate malformed model output.
2. Use `broken_llm` to simulate a provider failure.
3. Use `flaky_allm` to exercise a `429`, a timeout, and eventual retry behavior in the asynchronous classifier.
4. Confirm failure results are escalated and no customer-facing fact is fabricated.

### 8.5 API Tests

1. Execute the notebook cells defining `make_app`, stand-in callers, and tests.
2. Run `API_TESTS = run_tests([...])`.
3. Confirm the five checks pass: health, invalid input, real-model happy path, garbage output, and provider failure.
4. Expect the happy path to use Groq and potentially incur cost. The failure paths use stand-ins and do not require a live model call.
5. Do not run `pytest` as a project test command; no standalone test files or pytest configuration are present.

### Expected Results

1. The saved notebook reports `5/5 tests passed`.
2. A valid tracking request returns `200`, `action="SHARE_STATUS"`, `needs_human=false`, and an order-backed reply.
3. Invalid request bodies return `422`.
4. Garbage output/provider failure returns `200` with `action="ESCALATE"` and `needs_human=true`.

## 9. Monitoring and Logging

### Procedure

1. Review `log_json()` output as JSON lines in the notebook output.
2. For batch runs, use `request_id`, `ticket_id`, `model`, `prompt_version`, `intent`, `needs_human`, `latency_ms`, `tokens`, `attempts`, and `decided_by` to understand each result.
3. For API completions, inspect `ticket_done` fields: request ID, ticket ID, intent, action, human flag, duration, and error class or `null`.
4. For validation rejection, inspect `ticket_rejected`: request ID, path, and number of validation errors. The response carries the request ID.
5. Review `USAGE`, `tokens_for()`, `budget_report()`, and estimated cost outputs in the same live notebook session.
6. Do not infer the cache state, provider health, or real-time latency from saved output cells.

### Operational Boundaries

1. Explicit JSON logging avoids the ticket message itself, but ticket IDs may also be identifying data.
2. Model prompts are transmitted to Groq, and responses are stored in the local answer cache. Logging restraint does not prevent those data paths.
3. No metrics exporter, alert, centralized log store, tracing system, retention control, or monitoring dashboard is included.
4. No automatic alert or assignment is triggered by `needs_human`.

## 10. Error Handling and Recovery

| Condition | Implemented behavior | Operator action |
|---|---|---|
| Invalid API key | Client setup surfaces an authentication/configuration error | Stop execution; verify or rotate the key in the provider console; do not print it |
| Groq connection failure | Client setup reports a connection/network error; classifier/agent paths can fail safe | Check endpoint, network, and provider status; retry only after confirming service |
| Rate limit (`429`) | Sync helper retries retryable errors and honors `retry-after`; async classifier retries up to three attempts with capped backoff | Check current model quota and reduce test load; do not create an unbounded retry loop |
| Timeout | HTTP clients use 30 seconds; async batch uses a 30-second attempt timeout | Check provider/network; review attempts and final escalation |
| Invalid LLM JSON | Parser rejects it; default live classification may use a matching deterministic rule, otherwise fallback is `OTHER`/human | Preserve escalation; review model and prompt changes before retry |
| Pydantic validation failure | Label parsing returns invalid; API input errors become `422` | Correct caller input or evaluate model output contract; do not bypass schema validation |
| Tool failure / unknown order | Tools return an error observation; policy path may ask for the order ID or escalate | Confirm the mock data and reset state; no live order correction is available |
| Cache read/parse issue | Missing or invalid JSON cache initializes an empty cache in notebook setup | Verify `TS_CACHE_DIR` permissions/path; expect additional live calls if the cache is empty |
| API processing exception | Handler returns an escalation-shaped response and logs the exception class | Correlate request ID, inspect the notebook exception context, and keep case in manual review |
| Invalid API body | Custom FastAPI handler returns `422` and request ID | Correct fields/length and resubmit |
| `llm_lean()` raises `TypeError` | It passes `reasoning_effort` to `llm()`, which does not accept that keyword | Do not use this helper; the main demonstrated workflow does not depend on it |

### Recovery Procedure

1. Preserve the request ID, error class, notebook cell, and minimal sanitized context.
2. Do not copy secrets or full customer text into tickets, logs, or chat.
3. If the failure is an invalid key, endpoint, or model-access problem, correct configuration and rerun the setup cell.
4. If the failure is transient, retry a bounded operation after checking provider status and quota.
5. If the case was escalated, leave it escalated; do not manually assert facts that are absent from mock observations.
6. For persistent failures, stop the notebook run and refer the issue to the developer/provider owner. Do not disable output validation or verification as a workaround.

## 11. Security SOP

### Procedure

1. Store the Groq API key only in local `.env` or the notebook platform's secret store.
2. Never paste the key into source code, notebook output, terminal command arguments, screenshots, issue reports, or commits.
3. Before commit, verify that `.env` is ignored and not staged:

   ```powershell
   git check-ignore .env
   git status --short
   git --no-pager diff --cached --name-only
   ```

   Expected: `git check-ignore` identifies `.env`; it does not appear among staged paths.

4. Treat ticket text as data sent to an external provider. Use only approved synthetic data unless privacy and vendor reviews explicitly approve other data.
5. Avoid payment credentials, authentication secrets, and unnecessary personal data in test tickets.
6. Protect cache files and their parent directory. The cache stores model answers; responses may echo ticket or order information.
7. Do not mistake log omission of ticket text for end-to-end privacy. The cache and Groq request are separate data paths.
8. Treat `needs_human=true` as a flag in the response only. Do not claim a human was notified.
9. Before publishing, verify repository history and current files contain no credentials or personal data. Rotate any exposed API key immediately.
10. Confirm the project license and upstream dataset terms before copying or redistributing project contents.

### Pre- and Post-checks

1. Pre-check: use synthetic test tickets and confirm no real customer records are present in notebook outputs or cache.
2. Post-check: review staged files and diffs; ensure `.env`, local cache, runtime files, and unrelated changes are excluded.
3. If an exposure is suspected, stop using the key, revoke/rotate it with the provider, and follow the organization's incident process.

## 12. Backup and Recovery

1. **Cache:** Cache data is disposable for correctness but clearing it causes new API calls and possible costs. Before removal, verify the exact `CACHE_PATH` in the notebook and ensure its contents are not required for reproducibility. Do not use broad recursive deletion commands.
2. **Configuration:** Back up only the non-secret template `.env.example` and documented variable names. Do not back up or commit `.env` to a shared repository.
3. **Code/notebook:** Use Git branches and reviewed commits for project recovery. Notebook output may include sample data and is not a database backup.
4. **Mock state:** `reset_db()` restores `DB` from `ORDERS` in process memory. Restarting the kernel also discards mutations; there is no durable order-state recovery procedure.
5. **Repository recovery:** Clone the approved repository source again and reinstall the listed requirements. The project does not declare a release/tag policy or provide an external notebook builder source.

## 13. Maintenance Procedures

### 13.1 Updating Dependencies

1. Review package release notes and compatibility before updating.
2. Change only the dependency manifest through an approved change.
3. Recreate a clean virtual environment and install `requirements.txt`.
4. Run setup, classification, agent, API, and assert-based tests in order.
5. Record Python/package versions and any provider-facing behavior changes. No lockfile or CI matrix currently exists.

### 13.2 Updating Prompts or Rules

1. Change a named prompt/rule in the notebook and keep the JSON contract aligned with `TicketLabel`.
2. Run parser tests for valid, malformed, unknown-label, extra-field, and reasoning-field cases.
3. Evaluate all prompt versions on `DEV`; do not choose a prompt based on `TEST`.
4. After selection, evaluate the selected prompt on `TEST` and review per-label errors, invalid rate, cost, and escalation volume.
5. Review for unnecessary customer data and reasoning retention before sending any prompt to Groq.

### 13.3 Changing LLM Models

1. Confirm current Groq model availability and model IDs before changing configuration.
2. Verify model parameters and JSON-mode support against the current endpoint.
3. Run the same DEV/TEST protocol with fresh/cache-cleared conditions where budget permits.
4. Compare quality, invalid output rate, live latency, token usage, cost, and human escalation.
5. Document the evidence and rollback choice. The notebook's displayed prices and historical outputs are not authoritative current pricing.

### 13.4 Re-evaluation and Regression

1. Re-run dataset split checks and ensure DEV/TEST/POOL remain disjoint.
2. Re-run classification metrics and agent tool-policy tests after changes to labels, prompts, model IDs, or policy.
3. Run all five API tests. Note that the happy path calls Groq; failure paths use stand-ins.
4. Confirm factuality/policy counters and escalation behavior. Any non-zero failure must be investigated before accepting the change.
5. Record changes to outputs as actual execution results, not hand-edited expected metrics.

### 13.5 Token and Cost Review

1. Check current provider pricing and account quota.
2. Separate live API use from cache-served results.
3. Review per-model tokens and estimate cost with current rates.
4. Do not use cached latency as provider latency or notebook sample cost as a production budget.

## 14. Troubleshooting Reference Table

| Symptom | Check | Resolution / escalation |
|---|---|---|
| `GROQ_API_KEY` not found | Root `.env`, notebook working directory, variable name | Create `.env` from `.env.example`; never display the key |
| Groq says unauthorized | Key validity and model/account access | Rotate/check in provider console; stop repeated invalid requests |
| Model missing from account | `client.models.list()` check in setup cell | Verify current model access and update model ID only through review |
| Dataset does not load | Network/Hugging Face access and dataset availability | Retry later; follow upstream access rules |
| Cache contains old output | `CACHE_DIR` and exact `CACHE_PATH` | Confirm a targeted cache action; clearing it causes live calls/cost |
| Repeated `429` | Current Groq RPM/TPM/TPD limits and concurrent workload | Stop large runs; reduce load and recheck provider limits |
| Output marked `OTHER` | Parse result, confidence, deterministic rule, provider errors | Review manually; do not force a supported label without evidence |
| Order action refused | Order missing, state not eligible, policy boundary | Treat as expected safety behavior or review mock fixtures |
| API returns `422` | Required fields, text length, extra fields | Send a valid `TicketIn` request |
| No network API listener | Repository exposes only notebook `TestClient` | Do not invoke Uvicorn against an absent app module; deployment is not implemented |
| Builder cannot open its source | External `/mnt/user-data/uploads/...` file is absent | Use checked-in notebook; obtain reference notebook from its owner |
| Test latency near zero | Cache hit and saved execution state | Measure live calls separately; don't report cached timing as live |

## 15. Operational Checklist

### Before Execution

- [ ] Confirm repository root and selected Python/Jupyter environment.
- [ ] Install requirements in the selected environment.
- [ ] Confirm `GROQ_API_KEY` exists without printing it.
- [ ] Check model access, provider quota, and current pricing.
- [ ] Use synthetic data only unless external processing is explicitly approved.
- [ ] Confirm `.env` and cache are not staged or shared.

### During Execution

- [ ] Run notebook cells top-to-bottom.
- [ ] Check cache path and identify cached versus live calls.
- [ ] Reset the mock DB before stateful agent evaluation.
- [ ] Review low-confidence, invalid-output, and escalation results.
- [ ] Avoid logging or copying full ticket text and secrets.

### After Execution

- [ ] Confirm tests and evaluation outputs; note any live Groq call/cost.
- [ ] Review request IDs and JSON logs without exposing customer content.
- [ ] Confirm verification and policy failure counts are acceptable.
- [ ] Confirm escalations are understood as flags, not queue assignments.
- [ ] Review Git status and diffs before any commit.

## 16. Known Limitations and Escalation Guidelines

1. The backend is a deterministic synthetic order dataset in process memory; no real order/refund operation occurs.
2. The standalone API is a local Uvicorn entry point backed by generated mock order records. It is not a Kartly integration or deployed service.
3. The human handoff tool returns a mock object; there is no integrated queue or notification.
4. There is no API authentication, authorization, rate limit, persistent storage, external log sink, monitoring, or alerting.
5. Classification and factual verification are heuristic and tested on small constructed sets.
6. Provider model availability, pricing, quotas, Python compatibility, and dependency resolution require re-verification.
7. Saved outputs may reflect cache hits and should not be used as live performance claims.
8. `build_notebook.py` depends on an external input file absent from the repository.
9. Project licensing is not specified; dataset terms must be checked upstream.
10. The optional `llm_lean()` helper has a signature mismatch: it passes an unsupported `reasoning_effort` keyword to `llm()` and raises `TypeError` if called.

### Escalate for Manual Review When

1. Intent is `OTHER`, confidence is low, or classification is invalid.
2. Model calls fail, time out, or exhaust bounded retries.
3. The order cannot be found or necessary identifier is missing.
4. The requested operation falls outside mock policy eligibility.
5. A tool call or reply verification fails.
6. A customer would need an action that the six mock tools cannot perform.

If real customer tickets are ever involved, pause processing until a real human queue, ownership, retention, privacy review, API security controls, and documented service levels have been approved.

## 17. Change Management and Version History

1. Make changes on a reviewable Git branch and keep them limited to the approved scope.
2. For model/prompt/policy changes, include the evaluation evidence, live-versus-cached distinction, cost impact, and rollback plan.
3. For API or schema changes, update the README and this SOP in the same change.
4. Run the relevant notebook cells and assert-based checks; identify any tests that make live Groq calls.
5. Before commit, review `git status --short`, `git --no-pager diff --check`, and staged file names. Do not stage `.env`, cache contents, or unrelated files.
6. Record approved changes below. This table tracks documentation/SOP changes only; it is not a project release ledger.

| Version | Date | Change |
|---|---|---|
| 1.0 | 2026-12-28 | Initial SOP based on the checked-in notebook and repository files |
