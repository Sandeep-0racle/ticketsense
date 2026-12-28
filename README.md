# TicketSense

TicketSense is a notebook-based customer-support ticket classification and resolution prototype for Kartly, a fictional Indian e-commerce business. It classifies customer messages, resolves selected order requests against a seeded in-memory mock database, checks generated replies against observed data, and demonstrates a FastAPI interface with in-notebook tests.

> **Scope note:** This repository contains a Jupyter notebook, a notebook-building script, a dependency list, environment templates, and a runnable local FastAPI module (`main.py`). It does not contain a persistent business backend, a real deployed service, or separate pytest suite. The local API uses seeded mock order data and is not production-ready.

## Project Overview

Kartly's scenario describes roughly 5,000 customer messages per day. TicketSense explores a constrained workflow:

1. Assign one of 12 order-desk intents or `OTHER`.
2. Resolve a subset of order-related requests using tools over a synthetic order database and mock policy.
3. Validate model output and check answer claims against tool observations.
4. Route uncertain, unsupported, or failed work to a human by returning an escalation response.
5. Demonstrate async batch classification, logging, token estimates, and FastAPI request handling.

The implementation and saved execution outputs live in [TicketSense_Capstone.ipynb](./TicketSense_Capstone.ipynb).
Operational setup and recovery procedures are in [SOP_TicketSense.md](./SOP_TicketSense.md).

## Business Problem

Order-desk teams receive varied messages about orders, shipping, refunds, and cancellations. Manual triage can delay responses and make routine work expensive. A language model can help interpret natural language, but it can also misclassify requests or invent order details. TicketSense demonstrates a bounded alternative: combine intent classification with deterministic policy decisions, mock-system observations, structured output validation, and human escalation.

## Business Objectives

- Route common messages into a defined intent taxonomy.
- Compare prompt approaches and model sizes on held-out examples.
- Automate a limited set of order operations while enforcing scenario policy.
- Avoid sending unsupported facts in agent replies.
- Fail safely when the model, output, or order lookup is uncertain.
- Measure quality, latency, token usage, and estimated inference cost.

## Key Features

| Area | Implemented behavior |
|---|---|
| Classification | Zero-shot, few-shot, and a short-reasoning-field prompt variant; hybrid with deterministic intent rules |
| Labels | 12 supported intents plus `OTHER`; unknown or uncertain cases can require a human |
| Structured output | Pydantic `TicketLabel` validation; extra fields are rejected, except the optional `reasoning` key is removed before validation |
| Model access | OpenAI Python SDK against Groq's OpenAI-compatible Chat Completions endpoint |
| Resolution | JSON-protocol ReAct loop plus deterministic policy-based handling for recognized agent intents |
| Tools | Six functions over a synthetic, in-memory order/policy backend |
| Trust checks | Reply facts and actions checked against observations and policy; verification failures are replaced with a holding response |
| Batch processing | Async classification with a semaphore, 30-second per-attempt timeout, retry/backoff for transient failures, and fail-safe results |
| API demo | `GET /healthz` and `POST /tickets` defined by `make_app()` and exercised with FastAPI `TestClient` |
| Observability | JSON log lines, request IDs, latency and token metrics, attempt counts, and estimated cost helpers |

These are notebook features. The repository does not provide production integrations such as authentication, a real order service, persistent ticket storage, or a staffed human-queue connector.

## System Architecture

The notebook loads the public Bitext support dataset, prepares its evaluation sets, then runs the classification, agent, batch, and API exercises in order. Groq is an external model provider. Kartly's order records and policies are local mock data, not a connection to Kartly systems.

### Architecture Diagram

```mermaid
flowchart LR
    Dataset["Hugging Face Bitext dataset"] --> Prep["Notebook data preparation<br/>SAMPLE / DEV / TEST / POOL / AGENT_SET"]
    User["Customer ticket"] --> Classifier["Hybrid classifier<br/>rules + Groq LLM"]
    Classifier --> Schema["Pydantic label validation"]
    Schema -->|Supported agent intent| Agent["Policy resolver / JSON ReAct"]
    Schema -->|OTHER, low confidence, or invalid| Human["Escalation response"]
    Agent --> Tools["Agent tools"]
    Tools --> Mock["Seeded in-memory orders and policy"]
    Agent --> Verify["Observation and policy verification"]
    Verify -->|Verified| Reply["Ticket response"]
    Verify -->|Verification failure| Human
    Human --> Reply
    Classifier -. "OpenAI-compatible Chat Completions" .-> Groq["Groq API"]
    Agent -. "ReAct path when deterministic intent rule does not resolve" .-> Groq
    API["FastAPI make_app() in notebook"] --> Classifier
    API --> Reply
    Batch["Async batch classifier"] --> Classifier
    Classifier --> Logs["In-memory usage rows and JSON log lines"]
    Batch --> Logs
    API --> Logs
```

### Classification Workflow

```mermaid
flowchart TD
    A["Ticket text"] --> B["Build versioned system and user messages"]
    B --> C["Call Groq using selected model"]
    C --> D{"LLM reply parses and validates?"}
    D -->|No| E{"Default live caller and deterministic rule matches?"}
    E -->|Yes| F["Use rule label"]
    E -->|No| G["OTHER / low confidence / human"]
    D -->|Yes| H{"Deterministic rule matches?"}
    H -->|Yes| F
    H -->|No| I["Use validated model label"]
    F --> J{"Agent intent and not needs_human?"}
    I --> J
    J -->|Yes| K["Resolve against mock state"]
    J -->|No| G
    K --> L["Verify factual claims and action"]
    L -->|Pass| M["Return reply"]
    L -->|Fail| G
    G --> N["Return holding response and needs_human=true"]
```

## Technology Stack

| Component | Repository evidence |
|---|---|
| Python | Notebook uses Python 3.10+ syntax; notebook metadata records Python 3.15.0. No supported-version matrix is provided. |
| Jupyter | The primary implementation is an `.ipynb` notebook. A Jupyter-capable editor/runtime is needed to execute it. |
| Groq | External hosted API using `https://api.groq.com/openai/v1` by default |
| OpenAI SDK | Synchronous and asynchronous clients for Chat Completions |
| Models | `openai/gpt-oss-20b` and `openai/gpt-oss-120b` |
| Pydantic | Model-output and API input/output contracts |
| FastAPI | In-notebook app factory and API demonstration |
| Hugging Face Datasets | Loads the Bitext training dataset |
| HTTPX | Listed dependency used with the FastAPI test client stack |
| python-dotenv | Loads local `.env` variables |

## Project Directory Structure

```text
.
|-- TicketSense_Capstone.ipynb   # Implementation, demonstrations, saved outputs, and assert-based tests
|-- main.py                      # Runnable FastAPI app for the /healthz and /tickets endpoints
|-- build_notebook.py            # Fills cells in an external reference notebook; not a runtime entry point
|-- requirements.txt             # Python package requirements
|-- .env.example                 # Groq key name and optional endpoint/cache settings
|-- .gitignore                   # Ignores credentials, caches, virtual environments, and notebook runtime files
|-- README.md
`-- SOP_TicketSense.md
```

There is no `src/`, `tests/`, application module, deployment manifest, CI workflow, or repository `LICENSE` file in the inspected project. The dataset is downloaded at notebook runtime; it is not checked into the repository.

## Prerequisites

- Python 3.10 or later for syntax used by the notebook. The notebook metadata says Python 3.15.0, but that is not a declared support guarantee.
- A Jupyter-capable environment, such as VS Code with its Jupyter support or another notebook frontend.
- Internet access to download the dataset and call Groq.
- A Groq API key with access to the configured model IDs.
- CPU is sufficient for the notebook's local work; model inference is hosted by Groq. No GPU requirement is declared.

The dependency file does not install a notebook frontend or pin Python. Use the Jupyter environment you already use, and install a kernel package separately only if your frontend requires it.

## Installation and Environment Setup

Run these commands in Windows PowerShell from the repository root:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
python -m pip install -r requirements.txt
```

If PowerShell blocks activation, use the interpreter directly without changing execution policy:

```powershell
.\.venv\Scripts\python.exe -m pip install --upgrade pip
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
```

Open `TicketSense_Capstone.ipynb` in a notebook-capable editor and select the environment created above. Notebook support is not included in `requirements.txt`.

### Groq API Key Configuration

1. Create a local environment file from the safe template:

   ```powershell
   Copy-Item .env.example .env
   ```

2. Edit `.env` locally and replace the example value with a valid key. Do not paste the key into source, notebook cells, screenshots, issue trackers, or logs.
3. Keep `.env` untracked. `.gitignore` ignores `.env` and `.env.*` while allowing `.env.example`.
4. The notebook loads `.env` through `python-dotenv`. In Colab, it also supports Colab Secrets and a hidden prompt.
5. The endpoint can be overridden with `GROQ_BASE_URL`; its notebook default is `https://api.groq.com/openai/v1`.

Do not print `GROQ_API_KEY` to validate it. The setup cell checks model access and reports success or a provider/network error without printing the key.

### Dependency Installation

The current [requirements.txt](./requirements.txt) lists:

```text
openai>=1.40
datasets>=2.20
fastapi[standard]>=0.110
httpx>=0.27
pydantic>=2.6
python-dotenv>=1.0
```

These are minimum versions, not a lockfile; future installs may resolve newer releases. The notebook itself includes a package-install helper, but prefer installing the repository requirements into the selected environment before executing cells.

## Running the Project

### Run the FastAPI service

From the activated Windows PowerShell environment:

```powershell
python -m uvicorn main:app --reload --host 127.0.0.1 --port 8000
```

Open `http://127.0.0.1:8000/docs` for the generated API documentation or `http://127.0.0.1:8000/healthz` for the health check. `main.py` uses Groq only for classification requests; `/healthz` works without a Groq key.

Stop the server with `Ctrl+C`.

### Run the notebook workflow

To run the full notebook demonstration:

1. Open `TicketSense_Capstone.ipynb` in the selected Jupyter environment.
2. Configure `GROQ_API_KEY` before execution.
3. Execute cells from top to bottom, including setup cells 0.1-0.7 (notebook cells 3-13) before the tasks that depend on them.
4. Continue through the prompt evaluation, agent, async batch, FastAPI, and test sections in order.
5. Review the notebook outputs and the final success-criteria cell.

Executing the full notebook can make external Groq calls, consume quota, and use cached answers. The notebook has a disk cache; the cache location varies by environment. See [Logging and Monitoring](#logging-and-monitoring) and [Token Usage and Cost Management](#token-usage-and-cost-management).

`build_notebook.py` is not a normal project launcher. It expects `/mnt/user-data/uploads/ReferenceNotebookForTicketsense.ipynb` and writes to `/mnt/user-data/outputs/TicketSense_Capstone.ipynb` unless a destination argument is provided. The external source notebook is not present in this repository, so the script is not a self-contained way to rebuild or run the checked-in notebook.

## Understanding the Ticket Classification Workflow

### Dataset and Evaluation Method

The notebook loads `bitext/Bitext-customer-support-llm-chatbot-training-dataset` from Hugging Face, then maps the dataset's intents into Kartly's in-scope labels or `OTHER`.

- The saved notebook output reports 26,872 rows and 27 source intents. This count can change if the upstream dataset changes.
- A 20-ticket `SAMPLE` supports the zero-shot baseline.
- Seeded, disjoint `DEV`, `TEST`, and `POOL` sets contain 30, 60, and 30 tickets. The stratified split uses two, four, and two tickets per supported intent; `OTHER` uses six, 12, and six.
- `POOL` contributes few-shot examples. The notebook asserts that test messages do not leak into few-shot examples.
- A 32-ticket `AGENT_SET` exercises order-related actions against the mock backend.
- `DEV` selects the prompt version; `TEST` compares the two model sizes with the selected prompt. These are small, constructed evaluation splits, not production-scale validation.

### Supported Intents

| Intent | Meaning |
|---|---|
| `cancel_order` | Cancel an existing order |
| `change_order` | Change items, size, colour, or quantity on an order |
| `place_order` | Place a new order or ask how to order |
| `track_order` | Ask about order status, location, or arrival |
| `check_refund_policy` | Ask about refund rules |
| `get_refund` | Request money back for an order |
| `track_refund` | Ask about an existing refund |
| `change_shipping_address` | Change an existing order's shipping address |
| `set_up_shipping_address` | Add or set an account shipping address |
| `delivery_options` | Ask about available delivery methods |
| `delivery_period` | Ask how long delivery takes |
| `check_cancellation_fee` | Ask about cancellation fees |
| `OTHER` | Anything outside scope, uncertain, or requiring a person |

`OTHER` is the fallback/human-routing label; it is not a thirteenth supported order-desk intent.

### Prompt Engineering and Output Validation

Three prompt versions are defined in the notebook:

1. **Zero-shot (`v1-zero`)**: role, label descriptions, and a JSON output contract.
2. **Few-shot (`v2-fewshot`)**: zero-shot instructions plus examples drawn from `POOL`.
3. **Short-reasoning variant (`v3-cot`)**: asks for a one-sentence `reasoning` field before the label. The parser removes that field before Pydantic validation; it is a prompt experiment, not evidence that private reasoning should be stored or exposed.

The model is asked for `intent`, `confidence` (`high` or `low`), and a short summary. `TicketLabel` uses a literal intent and confidence set, prohibits other fields, and caps summary length at 120 characters. JSON parse and schema failures do not become accepted labels. For the default live caller, a deterministic rule match may still supply a label; otherwise the result defaults to `OTHER`, low confidence, and human handling.

The classifier is **hybrid**, not LLM-only: regular-expression and keyword rules can override the model's label for unambiguous patterns. Intent rules are heuristic and can misclassify novel phrasing.

## Understanding the ReAct Agent

The agent protocol alternates JSON tool requests with observations and a final JSON response. It has a six-step limit, checks tool names and argument-object shape, and requires a successful `get_order` observation before it may answer an order-bearing ticket with a non-escalation action.

The implementation also has a deterministic shortcut: when a supported agent intent can be inferred by the intent rules, `_policy_agent_result` decides from the mock order state without invoking the LLM ReAct loop. The model-backed ReAct path is used when that shortcut does not apply. This means the presence of a ReAct loop does not mean every API ticket is resolved by an LLM agent.

### Available Agent Tools

| Tool | Behavior |
|---|---|
| `get_order` | Read order details and derived days since delivery from the in-memory working database |
| `track_shipment` | Read status, courier, tracking ID, ship date, ETA, and delivery date |
| `get_refund_status` | Read the refund record |
| `get_policy` | Read one of the defined policy topics |
| `cancel_order` | In the mock database, cancel only `placed` or `packed` orders and mark a refund as processing |
| `handoff_to_human` | Return a mock `{ok, queue, reason}` result; it is not connected to a real queue |

The mock policy permits cancelling placed or packed orders, offers a return for qualifying shipped/recently delivered cancellations, and limits automatic refunds to delivered orders within seven days, at INR 5,000 or less, with no existing refund.

### Trust and Verification Mechanism

`verify()` checks that order IDs, amounts, dates, and tracking IDs in the reply appeared in tool observations; it checks that successful cancellations and refund starts have supporting observed state; and it rejects unresolved template placeholders. It also checks action/intent relationships. `gate()` replaces a failed verification with the fixed holding response and sets `needs_human=True`.

This is a narrow, regex- and rule-based verification layer over synthetic data. It is not a general factuality guarantee, security boundary, or verification against a live Kartly backend.

## FastAPI Integration

The notebook defines the original `make_app(call=llm) -> FastAPI` demonstration and [main.py](./main.py) exposes a runnable module-level `app`. Both define the same public paths and Pydantic request/response shape. The standalone module uses a seeded, in-memory mock order backend and can be started with Uvicorn. It remains a local demonstration: it has no authentication, persistent storage, or real human queue.

### API Endpoints

| Method and path | Behavior |
|---|---|
| `GET /healthz` | Returns `{"status": "ok"}`. This checks only that the route responds; it does not check Groq or the mock data. |
| `POST /tickets` | Validates `TicketIn`, classifies and optionally resolves the ticket, and returns `TicketOut`. |

`TicketIn` requires `ticket_id: str` and `text: str` with length 1-2,000. Extra fields are forbidden. `TicketOut` includes `request_id`, `intent`, `action`, `reply`, and `needs_human`.

#### Example Request

```json
{
  "ticket_id": "demo-agent",
  "text": "I can't see the status of order KRT-938487"
}
```

#### Example Successful Response

The following is a shape and example from the notebook's saved mock-data execution. Model/database state and current code determine actual values.

```json
{
  "request_id": "8648c933",
  "intent": "track_order",
  "action": "SHARE_STATUS",
  "reply": "Order KRT-938487 is currently placed.",
  "needs_human": false
}
```

The same request ID is returned in the `X-Request-ID` response header. IDs are short random UUID-derived values and are not an authentication mechanism.

#### Example Escalation Response

```json
{
  "request_id": "53bd9018",
  "intent": "OTHER",
  "action": "ESCALATE",
  "reply": "Thanks for writing to Kartly. A colleague is looking at your request and will reply within 24 hours.",
  "needs_human": true
}
```

The promise in this fixed mock reply is not evidence that an actual staffed queue or 24-hour service-level agreement exists.

#### In-Notebook API Test Example

Run this in the notebook after the setup and `make_app` cells:

```python
from fastapi.testclient import TestClient

client = TestClient(make_app())
response = client.post(
    "/tickets",
    json={
        "ticket_id": "demo-agent",
        "text": "I can't see the status of order KRT-938487",
    },
)
print(response.status_code)
print(response.headers.get("X-Request-ID"))
print(response.json())
```

This uses FastAPI's in-process client; it does not start a web server. The notebook has no authentication, API rate limiting, CORS policy, persistent storage, or production hosting configuration.

### API Validation and Error Handling

- Invalid request bodies are rejected by FastAPI with HTTP `422` and a request ID in `X-Request-ID`; the custom validation handler returns `request_id` and `detail`.
- A valid request whose classification or agent path fails is converted to the human holding response, generally with HTTP `200`.
- The request handler also catches exceptions and returns an escalation-shaped `TicketOut`; the caught exception class is recorded in its JSON log line.
- `GET /healthz` returns HTTP `200` with `{"status":"ok"}`.
- Response-model validation is provided by FastAPI/Pydantic. No custom global handler for unexpected response validation or process-level failures is implemented.

## Testing and Validation

The notebook defines five assert-based API checks and runs them using its own `run_tests([...])` helper. There are no standalone pytest files or configured test runner.

| Notebook test | Expected behavior |
|---|---|
| `test_healthz` | `GET /healthz` returns `200` and `{"status": "ok"}` |
| `test_bad_input_422` | Missing/empty/overlong text and an extra field each return `422` |
| `test_happy_path` | A shipped mock order is classified as `track_order` and produces `SHARE_STATUS` |
| `test_garbage_model_goes_to_human` | Invalid model text returns `200` and an escalation |
| `test_model_down_goes_to_human` | A stand-in provider failure returns a human escalation |

The saved notebook output reports `5/5 tests passed`. Only the happy-path test uses the real Groq caller; failure-path tests use stand-ins. To execute the checks, run the cells in order through the cell that defines `API_TESTS`; `pytest` is not a repository command.

The notebook also evaluates classification metrics and agent actions over fixed constructed splits. Its saved output reports 0.967 `DEV` accuracy for all three prompt variants, 0.983 `TEST` accuracy for both models, and 1.000 agent action accuracy. These are recorded notebook results, not a reproducible service-level guarantee or a substitute for broader evaluation.

## Logging and Monitoring

The notebook's `log_json()` emits one JSON line per classification or API event. Batch classification records request ID, ticket ID, model, prompt version, intent, human flag, latency, token count, attempt count, and decision source. API completion logs include request ID, ticket ID, intent, action, human flag, duration, and a caught exception class if applicable. Rejected API input logs path and number of validation errors.

Ticket text is not included in these explicit JSON log records. However, ticket content is sent to Groq as part of model prompts, and model answers are cached. Ticket IDs and response contents may also be sensitive. This notebook is not a full monitoring system: there is no log aggregator, metrics backend, alerting, tracing, retention policy, or queue dashboard.

## Token Usage and Cost Management

- `USAGE` holds in-process per-call usage rows. `tokens_for()` sums them by call tag; the notebook also estimates model cost.
- The cache avoids repeat live model calls for matching request parameters. Cached results retain the original token and latency figures in usage records, while the final budget summary can show zero *new* live tokens. Keep that distinction in mind.
- The default synchronous HTTP timeout is 30 seconds; default model output cap is 800 tokens. The async batch uses a 30-second per-attempt timeout and a maximum of three attempts for retryable failures.
- Async classification defaults to concurrency 3 and uses conservative per-model pacing constants of 6,500 tokens/minute and 25 requests/minute. These values are notebook assumptions; verify current Groq account limits.
- The notebook contains example USD-per-million-token prices. They can become stale and must be checked against current provider pricing before budgeting.
- Saved `TEST` outputs report estimated costs of `$0.088` per 1,000 tickets for `openai/gpt-oss-20b` and `$0.177` for `openai/gpt-oss-120b`, selecting the smaller model because both had equal saved accuracy. These figures are historical notebook output, not quotes.
- Recorded test latencies are extremely low because calls were cached in the saved execution. Do not treat them as live provider latency measurements.

On local non-Colab execution, the cache defaults to the system temporary directory `ticketsense_cache`. `TS_CACHE_DIR` overrides it. On Colab, the notebook can use Google Drive when `SAVE_CACHE_TO_DRIVE=True`, or a session-local `.cache` directory. Cache files are not credentials, but model outputs can contain customer or order details; protect and clear them according to data-handling requirements.

## Security Considerations

- Never commit `.env`; verify the staged file list before committing. `.gitignore` ignores `.env` and `.env.*` except `.env.example`.
- Do not log, print, or paste credentials. Rotate a key immediately if it is exposed.
- Only send data to Groq after confirming the applicable customer-data, privacy, and vendor requirements. The code transmits the ticket text to an external model service.
- Avoid placing payment credentials, authentication secrets, or unnecessary personal data in prompts.
- The notebook's logs omit ticket text, but that does not prevent the model provider or disk cache from handling prompt/response data.
- The API has no authentication or authorization, and the request ID is not a security control.
- The order database is synthetic and in memory; no real customer system is contacted.
- The project has no documented license. Confirm project and upstream dataset terms before redistribution.

## Error Handling and Human Escalation

Malformed LLM JSON, schema-invalid output, low confidence, `OTHER`, exhausted transient retries, timeouts, tool errors, unknown orders, policy-ineligible operations, and failed answer verification can all result in an escalation. The API encodes this as `action="ESCALATE"` and `needs_human=true` with a fixed holding reply.

Human escalation is represented in the result only. `handoff_to_human` is a mock function and there is no real ticket queue, notification, assignment, or follow-up workflow. The fixed reply's "within 24 hours" language is not operationally backed by this repository.

## Known Limitations

1. The notebook uses a small synthetic order database and policy, not Kartly production systems.
2. The standalone API uses a generated in-memory mock order database; it has no persistent Kartly order integration.
3. No authentication, authorization, rate limiting, persistent storage, deployment configuration, or real human handoff is implemented.
4. Intent rules are heuristic and can override the model. The evaluation data is small and based on a general support dataset mapped into an order-desk taxonomy.
5. The saved metrics include cached calls and should not be used as live latency or guaranteed accuracy claims.
6. Provider model IDs, pricing, availability, rate limits, Python compatibility, and package resolution may change.
7. There is no CI configuration, dependency lock, monitoring integration, data-retention policy, or project license.
8. The `build_notebook.py` script refers to an external reference notebook path absent from this repository.
9. The notebook's `llm_lean()` helper passes a `reasoning_effort` keyword to `llm()`, whose signature does not accept it. Calling that helper raises `TypeError`; it is not part of the demonstrated primary workflow.

## Future Enhancements

The following are recommendations only; they are not implemented:

- Connect tools to authenticated, permissioned order/refund services with idempotent writes.
- Add an authenticated API entry point, deployment configuration, API quotas, and production-grade secrets management.
- Integrate a real human queue and define escalation ownership and service levels.
- Add a lockfile, tested Python matrix, CI lint/type/test checks, and standalone automated tests.
- Expand evaluation with representative, reviewed, multilingual and adversarial examples; track per-label precision/recall and calibration.
- Add provider-side data controls, retention limits, cache expiration, and a documented customer-data policy.
- Add operational dashboards, alerts, structured error taxonomy, and latency/token/cost budgets.
- Review prompts, deterministic rules, and the short-reasoning variant for privacy, reliability, and unnecessary reasoning retention.

## Troubleshooting

| Symptom | Likely cause | Action |
|---|---|---|
| `No Groq API key found` | `.env` missing, key variable absent, or notebook started from an unexpected working directory | Check that `.env` is in the repository root and contains `GROQ_API_KEY`; do not print the value |
| Authentication error | Invalid, expired, or unauthorized key | Rotate/check the key in Groq's console and confirm model access |
| Cannot connect to Groq | Network/provider outage or incorrect `GROQ_BASE_URL` | Check network and provider status; verify endpoint override |
| Requested model not listed | Account lacks access or model ID changed | Verify current account model availability and update only after evaluation |
| Dataset download fails | Hugging Face unavailable, no internet, or rate limit | Retry later; configure Hugging Face access only if the upstream dataset requires it |
| Repeated API responses look stale | Matching request is being served from cache | Inspect `CACHE_DIR`/`CACHE_PATH`; clear only after confirming the targeted cache file and accepting extra calls/cost |
| Output routes to human | `OTHER`, low confidence, invalid output, provider failure, unknown order, or policy boundary | Inspect the structured decision fields and run a human review; do not weaken safety checks to force automation |
| `422` from `/tickets` | Request is missing fields, text is empty/over 2,000 chars, or includes an extra field | Match the `TicketIn` schema and inspect `detail` |
| Can't launch an API with Uvicorn | Virtual environment is missing or `main.py` is not selected | Activate the environment, run `python -m uvicorn main:app --host 127.0.0.1 --port 8000`, and confirm the root directory |
| `build_notebook.py` cannot find input | Its reference notebook is an external hard-coded path | Use the checked-in notebook; obtain the expected reference input before using the builder |

## Contributing Guidelines

1. Keep changes aligned with the actual notebook and its evaluation contracts.
2. Do not add credentials, customer data, or cache contents to commits.
3. For notebook changes, execute affected cells in order and update only outputs that reflect a real run.
4. Run the notebook's relevant assert-based checks and record any Groq-backed test's external-call/cost implications.
5. Review the diff for accidental changes to `.env`, notebook outputs, or unrelated project files.
6. Document limitations and distinguish working functionality from proposals.

## License and Dataset Attribution

The dataset is identified in the notebook as [Bitext Customer Support LLM Chatbot Training Dataset](https://huggingface.co/datasets/bitext/Bitext-customer-support-llm-chatbot-training-dataset). The notebook downloads the `train` split and maps its labels into the project taxonomy. Review the dataset's current terms and attribution requirements before redistribution.

No project `LICENSE` file was present in the inspected repository, so the project's license is **unspecified**. Do not assume that the repository or dataset is licensed for reuse; confirm and add appropriate license/attribution information before publishing.
