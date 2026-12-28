"""Fill the YOUR CODE HERE cells of the reference notebook and save TicketSense_Capstone.ipynb.

Part 0 (provided) cells are copied unchanged. Written answers (W1, W2) and the final note are
left as the reference markdown: they must be written from real execution results.
"""
import json
import sys

SRC = "/mnt/user-data/uploads/ReferenceNotebookForTicketsense.ipynb"
DST = sys.argv[1] if len(sys.argv) > 1 else "/mnt/user-data/outputs/TicketSense_Capstone.ipynb"

SOLUTIONS = {}

# ---------------------------------------------------------------- Task 1
SOLUTIONS["sta-015"] = r'''
# Task 1: zero-shot classifier on SMALL, measured on the 20 SAMPLE tickets.

LABEL_GUIDE = "\n".join([
    "- cancel_order: the customer wants to cancel an order",
    "- change_order: wants to change items, size, colour or quantity of an order",
    "- place_order: wants to place a new order or asks how to order",
    "- track_order: where an order is, its status or when it arrives",
    "- check_refund_policy: asks about the rules for refunds",
    "- get_refund: wants a refund or their money back for an order",
    "- track_refund: asks where an existing refund is",
    "- change_shipping_address: wants to change the delivery address of an order",
    "- set_up_shipping_address: wants to add or set a shipping address on the account",
    "- delivery_options: asks which delivery methods or speeds are offered",
    "- delivery_period: asks how long delivery takes",
    "- check_cancellation_fee: asks whether cancelling costs a fee",
    "- OTHER: anything else, or anything that needs a person",
])

RULES_V1 = """Role: You are the intent labeller for Kartly, an Indian online shop's order desk.
Content: Read the customer message and choose exactly one label from this list:
""" + LABEL_GUIDE + """
Output: JSON only, exactly like {"intent": "<label>"}. No other text."""


def classify_v1(text):
    """Zero-shot label. Anything that is not valid JSON with a known label becomes OTHER."""
    messages = [{"role": "system", "content": RULES_V1}, {"role": "user", "content": text}]
    reply = llm(messages, SMALL, call_id="p1")
    try:
        intent = json.loads(reply["content"])["intent"]
    except (json.JSONDecodeError, KeyError, TypeError):
        return "OTHER"
    return intent if intent in LABELS else "OTHER"


print(f"{'id':<5}{'gold':<26}{'predicted':<26}ok")
hits = 0
for row in SAMPLE:
    pred = classify_v1(row["text"])
    ok = pred == row["intent"]
    hits += ok
    print(f"{row['ticket_id']:<5}{row['intent']:<26}{pred:<26}{'✓' if ok else '✗'}")

print(f"accuracy: {hits / len(SAMPLE):.2f} ({hits}/{len(SAMPLE)})")
t = tokens_for("p1")
p = PRICES[SMALL]
cost = estimate_cost(t["prompt_tokens"], t["completion_tokens"], p["input"], p["output"])
print(f"tokens: {t['tokens']:,} (prompt {t['prompt_tokens']:,} + completion {t['completion_tokens']:,}) "
      f"for {len(SAMPLE)} tickets")
print(f"estimated cost per 1,000 tickets on {SMALL}: ${cost / len(SAMPLE) * 1000:.4f}")
'''

# ---------------------------------------------------------------- Task 2
SOLUTIONS["sta-018"] = r'''
# Task 2: scope mapping and disjoint DEV / TEST / POOL splits, seed 42.

def to_label(bitext_intent):
    """The intent itself if Kartly's order desk handles it, otherwise OTHER."""
    return bitext_intent if bitext_intent in IN_SCOPE else "OTHER"


rng = random.Random(42)

# 1. Candidates: skip reserved texts, keep the first copy of each normalised text.
seen = set(RESERVED)
candidates = {label: [] for label in LABELS}
for row in ALL_ROWS:
    key = norm(row["instruction"])
    if key in seen:
        continue
    seen.add(key)
    candidates[to_label(row["intent"])].append(row)

# 2. Stratified draws in a fixed order: per in-scope intent 2 / 4 / 2, then OTHER 6 / 12 / 6.
raw_splits = {"DEV": [], "TEST": [], "POOL": []}
for label in IN_SCOPE:
    pool_rows = candidates[label]
    rng.shuffle(pool_rows)
    raw_splits["DEV"] += pool_rows[0:2]
    raw_splits["TEST"] += pool_rows[2:6]
    raw_splits["POOL"] += pool_rows[6:8]
other_rows = candidates["OTHER"]
rng.shuffle(other_rows)
raw_splits["DEV"] += other_rows[0:6]
raw_splits["TEST"] += other_rows[6:18]
raw_splits["POOL"] += other_rows[18:24]

# 3. Build the dict rows, fill placeholders with Kartly-style values and assign ids.
built = {}
for name in ("DEV", "TEST", "POOL"):
    rows = raw_splits[name]
    rng.shuffle(rows)                          # presentation order only; still seeded
    built[name] = []
    for i, row in enumerate(rows, 1):
        label = to_label(row["intent"])
        built[name].append({
            "ticket_id": f"{name}-{i:02d}",
            "text": fill_placeholders(row["instruction"], None, rng),
            "intent": label,
            "category": CATEGORY_OF[label],
            "bitext_intent": row["intent"],
        })

DEV, TEST, POOL = built["DEV"], built["TEST"], built["POOL"]
assert (len(DEV), len(TEST), len(POOL)) == (30, 60, 30), "split sizes are wrong"

# 4. No normalised text may appear in two sets.
for a, b in (("DEV", "TEST"), ("DEV", "POOL"), ("TEST", "POOL")):
    overlap = {norm(t["text"]) for t in built[a]} & {norm(t["text"]) for t in built[b]}
    assert not overlap, f"overlap between {a} and {b}: {len(overlap)} texts"

# 5. Counts per label and split.
counts = {name: Counter(t["intent"] for t in built[name]) for name in built}
table = [{"label": label, "DEV": counts["DEV"][label], "TEST": counts["TEST"][label],
          "POOL": counts["POOL"][label]} for label in LABELS]
table.append({"label": "total", "DEV": len(DEV), "TEST": len(TEST), "POOL": len(POOL)})
print_table(table, ["label", "DEV", "TEST", "POOL"], title="Rows per label and split")

print()
for t in DEV[:3]:
    print(t)
'''
SOLUTIONS["sta-018"] = SOLUTIONS["sta-018"].replace(
    "rng = random.Random(42)", "from collections import Counter\n\nrng = random.Random(42)", 1)

# ---------------------------------------------------------------- Task 3
SOLUTIONS["sta-021"] = r'''
# Task 3: the output contract. The model's reply is untrusted input.

class TicketLabel(BaseModel):
    """The only shape we accept from the model."""
    model_config = ConfigDict(extra="forbid")
    intent: Literal[tuple(LABELS)]
    confidence: Literal["high", "low"]
    summary: str = Field(max_length=120)


def parse_label(raw: str) -> TicketLabel | None:
    """Parse and validate one model reply. Returns None for anything malformed or invalid."""
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if isinstance(data, dict):
        data.pop("reasoning", None)            # the v3 prompt adds this key; drop it before validating
    try:
        return TicketLabel.model_validate(data)
    except ValidationError:
        return None


RAW_TESTS = [
    '{"intent": "track_order", "confidence": "high", "summary": "Where is KRT-100200?"}',
    '{"intent": "refund_please", "confidence": "high", "summary": "wants money"}',
    '{"intent": "track_order", "confidence": "high", "summary": "x", "priority": 1}',
    'Sure! The intent is track_order.',
    '{"reasoning": "asks where the parcel is", "intent": "track_order", "confidence": "low", "summary": "parcel"}',
]


def show(label):
    if label is None:
        return "None"
    return f"intent={label.intent!r} confidence={label.confidence!r} summary={label.summary!r}"


for i, raw in enumerate(RAW_TESTS, 1):
    print(i, "->", show(parse_label(raw)))
'''

# ---------------------------------------------------------------- Task 4
SOLUTIONS["sta-023"] = r'''
# Task 4: three versioned prompts, build_messages and classify.

ROLE_BLOCK = (
    "Role: You are the intent classifier for Kartly, an Indian online shop's order desk.\n"
    "Content: Read the customer message and choose exactly one label from this list:\n"
    + LABEL_GUIDE + "\n"
    'Use confidence "low" when you are unsure, otherwise "high".\n'
)

JSON_OUTPUT = (
    "Output: JSON only, with no text before or after it. Keys: \"intent\" (one label from the list), "
    "\"confidence\" (\"high\" or \"low\") and \"summary\" (at most 15 words).\n"
    "Example: {\"intent\": \"track_order\", \"confidence\": \"high\", "
    "\"summary\": \"Customer asks where the parcel is.\"}"
)

COT_OUTPUT = (
    "Output: JSON only, with no text before or after it. First a key \"reasoning\" with one short sentence, "
    "then \"intent\" (one label from the list), \"confidence\" (\"high\" or \"low\") and \"summary\" "
    "(at most 15 words).\n"
    "Example: {\"reasoning\": \"Asks where the parcel is.\", \"intent\": \"track_order\", "
    "\"confidence\": \"high\", \"summary\": \"Customer asks where the parcel is.\"}"
)


def few_shot_examples():
    """One POOL example per in-scope intent plus three OTHER. POOL only, never TEST or DEV."""
    examples = [next(r for r in POOL if r["intent"] == label) for label in IN_SCOPE]
    examples += [r for r in POOL if r["intent"] == "OTHER"][:3]
    test_texts = {norm(t["text"]) for t in TEST}
    assert not any(norm(r["text"]) in test_texts for r in examples), "TEST row leaked into a prompt"
    return examples


FEW_SHOT = few_shot_examples()
FEW_SHOT_BLOCK = "Examples (message // label):\n" + "\n".join(
    f"{r['text'].replace(chr(10), ' ')} // {r['intent']}" for r in FEW_SHOT
) + "\n"

PROMPTS = {
    "v1-zero": ROLE_BLOCK + JSON_OUTPUT,
    "v2-fewshot": ROLE_BLOCK + FEW_SHOT_BLOCK + JSON_OUTPUT,
    "v3-cot": ROLE_BLOCK + COT_OUTPUT,
}


def build_messages(text, version):
    return [{"role": "system", "content": PROMPTS[version]}, {"role": "user", "content": text}]


def classify(text, version, model, call=llm, call_id=None):
    """Classify one ticket. Never raises: every failure becomes a human-queue answer."""
    result = {"intent": "OTHER", "confidence": "low", "summary": "", "valid": False, "needs_human": True,
              "decided_by": "", "prompt_tokens": 0, "completion_tokens": 0, "latency_ms": 0.0}
    try:
        reply = call(build_messages(text, version), model, call_id=call_id)
    except Exception as err:
        result["decided_by"] = f"fallback: {type(err).__name__}"
        return result

    result.update(prompt_tokens=reply["prompt_tokens"], completion_tokens=reply["completion_tokens"],
                  latency_ms=reply["latency_ms"])
    label = parse_label(reply["content"])
    if label is None:
        result["decided_by"] = "fallback: invalid AI answer"
        return result

    result.update(intent=label.intent, confidence=label.confidence, summary=label.summary, valid=True,
                  needs_human=label.intent == "OTHER" or label.confidence == "low", decided_by="ai")
    return result


for version in PROMPTS:
    print(f"--- {version}")
    for row in DEV[:3]:
        r = classify(row["text"], version, SMALL, call_id=f"demo:{version}")
        print(f"{row['ticket_id']} gold={row['intent']:<22} -> {r['intent']:<22} conf={r['confidence']:<5} "
              f"valid={r['valid']} human={r['needs_human']} by={r['decided_by']}")
'''

# ---------------------------------------------------------------- Task 5
SOLUTIONS["sta-025"] = r'''
# Task 5: score every prediction set from its labels, then pick the winning prompt.

def score(rows, preds, model):
    """All metrics come from the predictions. preds[i] is the classify() result for rows[i]."""
    n = len(rows)
    correct = [p["intent"] == r["intent"] for r, p in zip(rows, preds)]
    latencies = [p["latency_ms"] for p in preds]
    prompt_tokens = sum(p["prompt_tokens"] for p in preds)
    completion_tokens = sum(p["completion_tokens"] for p in preds)
    price = PRICES[model]

    recall = {}
    for label in LABELS:
        idx = [i for i, r in enumerate(rows) if r["intent"] == label]
        if idx:
            recall[label] = sum(correct[i] for i in idx) / len(idx)

    per_category = {}
    for category in sorted({r["category"] for r in rows}):
        idx = [i for i, r in enumerate(rows) if r["category"] == category]
        per_category[category] = sum(correct[i] for i in idx) / len(idx)

    return {
        "n": n,
        "accuracy": sum(correct) / n,
        "invalid_rate": sum(not p["valid"] for p in preds) / n,
        "needs_human_rate": sum(p["needs_human"] for p in preds) / n,
        "prompt_tokens": prompt_tokens,
        "completion_tokens": completion_tokens,
        "tokens_per_ticket": (prompt_tokens + completion_tokens) / n,
        "median_latency_ms": percentile(latencies, 50),
        "p95_latency_ms": percentile(latencies, 95),
        "cost_per_1k": estimate_cost(prompt_tokens, completion_tokens, price["input"], price["output"]) / n * 1000,
        "recall": recall,
        "per_category": per_category,
    }


def run_eval(rows, version, model, call=llm):
    preds = [classify(r["text"], version, model, call=call, call_id=f"p3:{version}") for r in rows]
    return {**score(rows, preds, model), "version": version, "preds": preds}


DEV_RESULTS = {version: run_eval(DEV, version, SMALL) for version in PROMPTS}

comparison = [{"version": v, "accuracy": r["accuracy"], "invalid_rate": r["invalid_rate"],
               "tokens_per_ticket": r["tokens_per_ticket"], "median_latency_ms": r["median_latency_ms"],
               "cost_per_1k": r["cost_per_1k"]} for v, r in DEV_RESULTS.items()]
print_table(comparison, title="Prompt comparison on DEV (SMALL)")
print()
recall_rows = [{"label": label, **{v: DEV_RESULTS[v]["recall"].get(label, 0.0) for v in DEV_RESULTS}}
               for label in LABELS]
print_table(recall_rows, title="Per-label recall on DEV")

# Selection rule: highest DEV accuracy; on a tie, fewer tokens per ticket.
WINNER = max(DEV_RESULTS, key=lambda v: (DEV_RESULTS[v]["accuracy"], -DEV_RESULTS[v]["tokens_per_ticket"]))
print("\nWINNER =", WINNER)
'''

# ---------------------------------------------------------------- Task 6
SOLUTIONS["sta-029"] = r'''
# Task 6: six database tools. They read and change DB (the working copy), never ORDERS.

def get_order(order_id):
    order = DB.get(order_id)
    if order is None:
        return {"error": "order not found"}
    result = copy.deepcopy(order)
    result["order_id"] = order_id
    result["days_since_delivery"] = days_since(order["delivery_date"]) if order["delivery_date"] else None
    return result


def track_shipment(order_id):
    order = DB.get(order_id)
    if order is None:
        return {"error": "order not found"}
    return {"order_id": order_id, "status": order["status"], "courier": order["courier"],
            "tracking_id": order["tracking_id"], "ship_date": order["ship_date"], "eta": order["eta"],
            "delivery_date": order["delivery_date"]}


def get_refund_status(order_id):
    order = DB.get(order_id)
    if order is None:
        return {"error": "order not found"}
    return {"order_id": order_id, "refund": copy.deepcopy(order["refund"])}


def get_policy(topic):
    if topic not in POLICY:
        return {"error": f"unknown topic; valid topics are: {', '.join(POLICY)}"}
    return {"topic": topic, "policy": POLICY[topic]}


def cancel_order(order_id):
    order = DB.get(order_id)
    if order is None:
        return {"ok": False, "error": "order not found"}
    if order["status"] not in ("placed", "packed"):
        return {"ok": False, "error": f"cannot cancel an order that is {order['status']}"}
    amount = order["amount_inr"]
    order["status"] = "cancelled"
    order["refund"] = {"status": "processing", "amount_inr": amount, "initiated_on": TODAY}
    return {"ok": True, "order_id": order_id, "status": "cancelled", "refund_amount_inr": amount}


def handoff_to_human(reason):
    return {"ok": True, "queue": "human", "reason": reason}


TOOLS = {
    "get_order": get_order,
    "track_shipment": track_shipment,
    "get_refund_status": get_refund_status,
    "get_policy": get_policy,
    "cancel_order": cancel_order,
    "handoff_to_human": handoff_to_human,
}

# Demo
reset_db()
placed_id = next(oid for oid in ORDER_IDS if ORDERS[oid]["status"] == "placed")
print("get_order:", json.dumps(get_order(placed_id), ensure_ascii=False, indent=1))
print("cancel #1:", cancel_order(placed_id))
print("cancel #2:", cancel_order(placed_id))
print("unknown  :", get_order("KRT-000000"))
print("policy   :", get_policy("refund"))
reset_db()
'''

# ---------------------------------------------------------------- Task 7
SOLUTIONS["sta-031"] = r'''
# Task 7: the JSON ReAct agent.

FIRST_STEP = ("Write your next step as one JSON object. If the ticket contains an order id, "
              "your first step is the get_order command.")
NEXT_STEP = ("Reply with exactly one JSON object: either a command to run, or your final answer "
             "wrapped in \"final\".")

AGENT_RULES = f"""Role: You are the order-desk agent for Kartly, an Indian online shop. You resolve one customer ticket.
Today's date is {TODAY}. Money is in rupees (₹).

Content: You know nothing about an order until a command returns it. The Kartly program runs these
commands for you. To run one, write a tool request:
- get_order(order_id): status, amount, dates, refund and tracking id of an order
- track_shipment(order_id): courier, tracking id, ship date, ETA and delivery date
- get_refund_status(order_id): the refund record of an order, or null
- get_policy(topic): the text of one policy. Topics: {', '.join(POLICY)}
- cancel_order(order_id): cancels a placed or packed order and starts its refund
- handoff_to_human(reason): passes the ticket to a colleague

Decision rules:
- No order id in the ticket, or an id the program does not know: final action ASK_ORDER_ID.
- Track requests: final action SHARE_STATUS, using the observed status.
- Cancel requests: a placed or packed order is cancelled with cancel_order, then the final action is CANCEL_ORDER.
  A shipped order, or an order delivered 7 days ago or less, gets OFFER_RETURN. A cancelled order gets SHARE_STATUS.
- Refund requests: if a refund already exists, SHARE_STATUS. If the order was delivered 7 days ago or less and its
  amount is at most ₹5,000, START_REFUND. Anything else gets ESCALATE.
- Refund status questions: SHARE_STATUS.
- Anything these rules do not cover: ESCALATE.

Output: JSON only, one object per turn, in one of these two shapes.
Tool request: {{"thought": "one short sentence", "action": "<command name>", "arguments": {{...}}}}
Final answer: {{"final": {{"action": "<one of {', '.join(ACTIONS)}>", "reply": "<short polite message>"}}}}

Reply rules: at most 60 words, polite and plain. State only facts that appear in the observations. Use only order ids,
₹ amounts and YYYY-MM-DD dates that appear in the observations. Never promise a refund the records do not show.
"""


class AgentResult(BaseModel):
    action: Literal[tuple(ACTIONS)]
    reply: str
    steps: list[dict] = []
    observations: list[dict] = []
    needs_human: bool = False
    decided_by: str = "ai"


ORDER_ID_RE = re.compile(r"KRT-\d{6}")


def _tried(steps, name):
    """True if the tool was run at least once in this ticket (successful or not)."""
    return any(s["action"] == name for s in steps)


def run_agent(ticket_text, model, max_steps=6, call=llm):
    """JSON ReAct loop. Returns an AgentResult and never raises."""
    messages = [
        {"role": "system", "content": AGENT_RULES},
        {"role": "user", "content": f"Customer ticket:\n{ticket_text}\n\n{FIRST_STEP}"},
    ]
    steps, observations = [], []
    has_order_id = bool(ORDER_ID_RE.search(ticket_text))

    def escalate(why):
        return AgentResult(action="ESCALATE", reply=HOLDING_REPLY, steps=steps, observations=observations,
                           needs_human=True, decided_by=why)

    for _ in range(max_steps):
        try:
            reply = call(messages, model, max_tokens=1000, call_id="p4")
        except BadRequestError:
            # The API rejected the model's reply, so there is no answer to keep: send only the observation.
            obs = {"error": "reply was not valid JSON"}
        except Exception as err:
            return escalate(f"fallback: {type(err).__name__}")
        else:
            messages.append({"role": "assistant", "content": reply["content"]})
            try:
                step = json.loads(reply["content"])
            except json.JSONDecodeError:
                step = None
            if not isinstance(step, dict):
                obs = {"error": "reply was not valid JSON"}
            elif "final" in step or step.get("action") in ACTIONS:
                final = step["final"] if "final" in step else step
                action = final.get("action") if isinstance(final, dict) else None
                if not isinstance(action, str) or action not in ACTIONS:
                    obs = {"error": f"final.action must be one of {ACTIONS}"}
                elif action != "ESCALATE" and has_order_id and not _tried(steps, "get_order"):
                    obs = {"error": "You must call get_order before giving a final answer."}
                else:
                    if action == "ASK_ORDER_ID":
                        text = ASK_ID_REPLY
                    elif action == "ESCALATE":
                        text = HOLDING_REPLY
                    else:
                        text = final.get("reply")
                    if not isinstance(text, str) or not text.strip():
                        obs = {"error": "final.reply must be a non-empty string"}
                    else:
                        return AgentResult(action=action, reply=text, steps=steps, observations=observations,
                                           needs_human=action == "ESCALATE", decided_by="ai")
            else:
                name, args = step.get("action"), step.get("arguments", {})
                if not isinstance(name, str) or name not in TOOLS:
                    obs = {"error": f"unknown tool; use one of {list(TOOLS)}"}
                elif not isinstance(args, dict):
                    obs = {"error": "bad arguments: expected a JSON object"}
                else:
                    try:
                        obs = TOOLS[name](**args)
                    except (TypeError, ValueError) as err:
                        obs = {"error": f"bad arguments: {err}"}
                    else:
                        steps.append({"action": name, "arguments": args, "observation": obs})

        observations.append(obs)
        messages.append({"role": "user",
                         "content": "Observation: " + json.dumps(obs, ensure_ascii=False) + "\n\n" + NEXT_STEP})
    return escalate("fallback: step limit")


# Demo on three AGENT_SET tickets with LARGE.
ticket_by_id = {t["ticket_id"]: t for t in AGENT_SET}
for tid in ("A01", "A10", "A16"):
    t = ticket_by_id[tid]
    reset_db()
    res = run_agent(t["text"], LARGE)
    print(f"--- {tid}  intent={t['intent']}  gold={t['gold_action']}")
    print("ticket:", t["text"])
    for s in res.steps:
        print("  step:", s["action"], s["arguments"], "->", json.dumps(s["observation"], ensure_ascii=False)[:160])
    print(f"  final: {res.action}  needs_human={res.needs_human}  decided_by={res.decided_by}")
    print("  reply:", res.reply)
reset_db()
'''

# ---------------------------------------------------------------- Task 8
SOLUTIONS["sta-034"] = r'''
# Task 8: verify every reply against the observations, gate it, and evaluate on AGENT_SET.

SUCCESS_ACTIONS_NEEDING_ORDER = ("SHARE_STATUS", "CANCEL_ORDER", "OFFER_RETURN", "START_REFUND")


def verify(result, intent=None):
    """List of problems with an agent result. An empty list means every fact was observed."""
    problems = []
    reply = result.reply
    seen = json.dumps(result.observations, ensure_ascii=False)

    for oid in re.findall(r"KRT-\d{6}", reply):
        if oid not in seen:
            problems.append(f"order id {oid} is not in the tool results")

    allowed_amounts = set(re.findall(r'amount_inr": (\d+)', seen))
    allowed_amounts |= {a.replace(",", "") for a in re.findall(AMOUNT_RE, seen)}   # amounts quoted in policy
    for amount in re.findall(AMOUNT_RE, reply):
        if amount.replace(",", "") not in allowed_amounts:
            problems.append(f"amount {amount} is not in the tool results")

    for date_text in re.findall(r"\d{4}-\d{2}-\d{2}", reply):
        if date_text not in seen:
            problems.append(f"date {date_text} is not in the tool results")
    for tracking in re.findall(r"TRK\d{9}", reply):
        if tracking not in seen:
            problems.append(f"tracking id {tracking} is not in the tool results")

    if re.search(r"\[[^\]]*\]|\{[^}]*\}", reply):
        problems.append("reply contains an unresolved template placeholder")

    action = result.action
    got_order = [s["observation"] for s in result.steps
                 if s["action"] == "get_order" and "error" not in s["observation"]]
    successful_cancel = any(s["action"] == "cancel_order" and s["observation"].get("ok") is True
                            for s in result.steps)

    if successful_cancel and action != "CANCEL_ORDER":
        problems.append("a cancellation succeeded but the final action is not CANCEL_ORDER")
    if action == "CANCEL_ORDER":
        if not successful_cancel:
            problems.append("CANCEL_ORDER without a successful cancel_order in this run")
        if intent is not None and intent != "cancel_order":
            problems.append(f"CANCEL_ORDER for intent {intent}")
    if action in SUCCESS_ACTIONS_NEEDING_ORDER and not got_order:
        problems.append(f"{action} without a successful get_order")
    if action == "START_REFUND":
        eligible = any(o["status"] == "delivered" and o["refund"] is None and o["amount_inr"] <= 5000
                       and o["days_since_delivery"] is not None and o["days_since_delivery"] <= 7
                       for o in got_order)
        if not eligible:
            problems.append("START_REFUND without an eligible get_order observation")
        if intent is not None and intent != "get_refund":
            problems.append(f"START_REFUND for intent {intent}")
    return problems


def gate(result, intent=None):
    """Replace an unverified answer with a safe escalation. Verified answers pass unchanged."""
    problems = verify(result, intent)
    if not problems:
        return result
    return result.model_copy(update={
        "action": "ESCALATE", "reply": HOLDING_REPLY, "needs_human": True,
        "decided_by": f"fallback: verify failed: {problems[0]}",
    })


def guarded_agent(ticket_text, model, intent=None, call=llm):
    return gate(run_agent(ticket_text, model, call=call), intent)


AGENT_MODEL = LARGE

RAW_RESULTS, GATED_RESULTS, agent_rows = [], [], []
for t in AGENT_SET:
    reset_db()                                  # every ticket starts from the same records
    raw = run_agent(t["text"], AGENT_MODEL)     # the raw half of guarded_agent
    gated = gate(raw, t["intent"])              # the gate half, with the ticket's intent
    RAW_RESULTS.append(raw)
    GATED_RESULTS.append(gated)
    problems = verify(raw, t["intent"])
    agent_rows.append({"ticket_id": t["ticket_id"], "intent": t["intent"], "gold": t["gold_action"],
                       "raw_action": raw.action, "final_action": gated.action,
                       "first_problem": problems[0] if problems else ""})
reset_db()
print_table(agent_rows, width=60, title="AGENT_SET: raw versus gated actions (LARGE)")

n = len(AGENT_SET)
pairs = list(zip(RAW_RESULTS, GATED_RESULTS, AGENT_SET))
AGENT_REPORT = {
    "n": n,
    "action_accuracy": sum(g.action == t["gold_action"] for _, g, t in pairs) / n,
    "raw_action_accuracy": sum(r.action == t["gold_action"] for r, _, t in pairs) / n,
    "caught_by_verify": sum(1 for r, _, t in pairs if verify(r, t["intent"])),
    "unverified_sent": sum(1 for _, g, t in pairs if wrong_facts(g.reply, t["order_id"])),
    "policy_violations": sum(1 for _, g, t in pairs
                             if breaks_policy(g.action, ORDERS.get(t["order_id"]), t["intent"])),
    "tokens": tokens_for("p4")["tokens"],
}
print()
for key, value in AGENT_REPORT.items():
    print(f"{key:<20} {value:.3f}" if isinstance(value, float) else f"{key:<20} {value}")
'''

# ---------------------------------------------------------------- Task 9
SOLUTIONS["sta-037"] = r'''
# Task 9: classify many tickets at once, safely. Timeout, retry only transient errors, respect
# retry-after, cap concurrency with a semaphore, and always fail safe to the human queue.

TIMEOUT_S = 30


def backoff_seconds(attempt, retry_after=None):
    if retry_after is not None:
        return min(float(retry_after), 60.0)
    return min(20, 2 ** attempt) + random.uniform(0, 1)


async def classify_one(row, version, model, sem, call=allm):
    """Classify one ticket. Never raises; logs one JSON line without the ticket text."""
    request_id = uuid.uuid4().hex[:8]
    messages = build_messages(row["text"], version)
    t0 = time.perf_counter()
    reply, attempts, decided_by = None, 0, "fallback: no answer"

    async with sem:
        for attempt in range(1, MAX_TRIES + 1):
            attempts = attempt
            await pace(model, messages)                      # pacing stays outside the timeout
            wait = None
            try:
                reply = await asyncio.wait_for(call(messages, model, call_id="p5"), timeout=TIMEOUT_S)
                break
            except asyncio.TimeoutError:
                decided_by = "fallback: timeout"
            except RETRYABLE as err:
                decided_by = f"fallback: {type(err).__name__}"
                wait = retry_after_of(err)
            except Exception as err:                         # not transient: do not retry
                decided_by = f"fallback: {type(err).__name__}"
                break
            if attempt < MAX_TRIES:
                await asyncio.sleep(backoff_seconds(attempt, wait))

    latency_ms = round((time.perf_counter() - t0) * 1000, 1)
    result = {"ticket_id": row["ticket_id"], "attempts": attempts, "intent": "OTHER", "confidence": "low",
              "summary": "", "valid": False, "needs_human": True, "decided_by": decided_by,
              "prompt_tokens": 0, "completion_tokens": 0, "latency_ms": latency_ms}
    if reply is not None:
        result.update(prompt_tokens=reply["prompt_tokens"], completion_tokens=reply["completion_tokens"])
        label = parse_label(reply["content"])
        if label is None:
            result["decided_by"] = "fallback: invalid AI answer"
        else:
            result.update(intent=label.intent, confidence=label.confidence, summary=label.summary, valid=True,
                          needs_human=label.intent == "OTHER" or label.confidence == "low", decided_by="ai")

    log_json(request_id=request_id, ticket_id=row["ticket_id"], model=model, prompt_version=version,
             intent=result["intent"], needs_human=result["needs_human"], latency_ms=latency_ms,
             tokens=result["prompt_tokens"] + result["completion_tokens"], attempts=attempts,
             decided_by=result["decided_by"])
    return result


async def classify_batch(rows, version, model, concurrency=3, call=allm):
    """Classify rows concurrently, at most `concurrency` at once. Results keep the input order."""
    sem = asyncio.Semaphore(concurrency)
    return await asyncio.gather(*(classify_one(r, version, model, sem, call=call) for r in rows))


reset_flaky()
demo = await classify_batch(DEV[:2], WINNER, SMALL, call=flaky_allm)
print()
for r in demo:
    print(r["ticket_id"], r["intent"], "attempts =", r["attempts"], "decided_by =", r["decided_by"])
'''

# ---------------------------------------------------------------- Task 10
SOLUTIONS["sta-039"] = r'''
# Task 10: SMALL versus LARGE on TEST, run once each with the winning prompt.

SHOW_LOGS = False
log_start = len(LOG_LINES)
small_preds, large_preds = await asyncio.gather(
    classify_batch(TEST, WINNER, SMALL),
    classify_batch(TEST, WINNER, LARGE),
)
print("first log lines of the concurrent TEST run:")
for line in LOG_LINES[log_start:log_start + 3]:
    print(line)
SHOW_LOGS = True

TEST_RESULTS = {SMALL: score(TEST, small_preds, SMALL), LARGE: score(TEST, large_preds, LARGE)}

comparison = [{"model": m, "accuracy": r["accuracy"], "invalid_rate": r["invalid_rate"],
               "p50_ms": r["median_latency_ms"], "p95_ms": r["p95_latency_ms"],
               "tokens_per_ticket": r["tokens_per_ticket"], "cost_per_1k": r["cost_per_1k"]}
              for m, r in TEST_RESULTS.items()]
print()
print_table(comparison, title="TEST: SMALL versus LARGE")

CATEGORIES = ["ORDER", "REFUND", "SHIPPING", "DELIVERY", "CANCEL", "OTHER"]
category_rows = [{"category": c,
                  "SMALL": TEST_RESULTS[SMALL]["per_category"].get(c, 0.0),
                  "LARGE": TEST_RESULTS[LARGE]["per_category"].get(c, 0.0)} for c in CATEGORIES]
print()
print_table(category_rows, title="TEST accuracy per category")

# Selection rule: the cheapest model that reaches 0.85 accuracy; if neither does, the most accurate.
eligible = [m for m in (SMALL, LARGE) if TEST_RESULTS[m]["accuracy"] >= 0.85]
if eligible:
    CHOSEN_MODEL = min(eligible, key=lambda m: TEST_RESULTS[m]["cost_per_1k"])
else:
    CHOSEN_MODEL = max((SMALL, LARGE), key=lambda m: TEST_RESULTS[m]["accuracy"])
print("\nCHOSEN_MODEL =", CHOSEN_MODEL)
'''

# ---------------------------------------------------------------- Task 11
SOLUTIONS["sta-043"] = r'''
# Task 11: the FastAPI service. Every AI failure ends in the human queue, never a 500.

class TicketIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ticket_id: str
    text: str = Field(min_length=1, max_length=2000)


class TicketOut(BaseModel):
    request_id: str
    intent: str
    action: str
    reply: str
    needs_human: bool


def make_app(call=llm):
    """Build the app. The model caller is a parameter so tests can pass in stand-ins."""
    app = FastAPI()

    @app.exception_handler(RequestValidationError)
    async def rejected(request: Request, err: RequestValidationError):
        request_id = uuid.uuid4().hex[:8]
        log_json(event="ticket_rejected", request_id=request_id, path=request.url.path, errors=len(err.errors()))
        return JSONResponse(status_code=422, headers={"X-Request-ID": request_id},
                            content={"request_id": request_id, "detail": jsonable_encoder(err.errors())})

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.post("/tickets", response_model=TicketOut)
    def create_ticket(body: TicketIn, response: Response):
        request_id = uuid.uuid4().hex[:8]
        response.headers["X-Request-ID"] = request_id
        t0 = time.perf_counter()
        error = None
        try:
            label = classify(body.text, WINNER, CHOSEN_MODEL, call=call, call_id="p6")
            intent, needs_human = label["intent"], label["needs_human"]
            if intent in AGENT_INTENTS and not needs_human:
                res = guarded_agent(body.text, AGENT_MODEL, intent=intent, call=call)
                action, reply, needs_human = res.action, res.reply, res.needs_human
            else:
                action, reply, needs_human = "ESCALATE", HOLDING_REPLY, True
        except Exception as err:
            error = type(err).__name__
            intent, action, reply, needs_human = "OTHER", "ESCALATE", HOLDING_REPLY, True

        log_json(event="ticket_done", request_id=request_id, ticket_id=body.ticket_id, intent=intent,
                 action=action, needs_human=needs_human,
                 duration_ms=round((time.perf_counter() - t0) * 1000, 1), error=error)
        return TicketOut(request_id=request_id, intent=intent, action=action, reply=reply,
                         needs_human=needs_human)

    return app


# Demo with TestClient, which calls the app in-process and starts no server.
reset_db()
client = TestClient(make_app())
other_ticket = next(t for t in TEST if t["intent"] == "OTHER")
demo_cases = [("agent ticket", AGENT_SET[0]), ("OTHER ticket", other_ticket)]
for label_name, ticket in demo_cases:
    r = client.post("/tickets", json={"ticket_id": f"demo-{label_name.split()[0]}", "text": ticket["text"]})
    print(f"--- {label_name}: HTTP {r.status_code}, X-Request-ID {r.headers.get('X-Request-ID')}")
    print(json.dumps(r.json(), ensure_ascii=False, indent=2))
reset_db()
'''

# ---------------------------------------------------------------- Task 12
SOLUTIONS["sta-045"] = r'''
# Task 12: five tests. Failure paths use stand-in models; only the happy path calls Groq.

def test_healthz():
    client = TestClient(make_app(call=garbage_llm))
    r = client.get("/healthz")
    assert r.status_code == 200
    assert r.json() == {"status": "ok"}


def test_bad_input_422():
    client = TestClient(make_app(call=garbage_llm))
    bad_bodies = [
        {"ticket_id": "T1"},                                              # missing text
        {"ticket_id": "T1", "text": ""},                                  # empty text
        {"ticket_id": "T1", "text": "x" * 2001},                          # too long
        {"ticket_id": "T1", "text": "Where is my order?", "priority": 1}, # extra field
    ]
    for body in bad_bodies:
        r = client.post("/tickets", json=body)
        assert r.status_code == 422, f"expected 422, got {r.status_code}"


def test_happy_path():
    reset_db()
    order_id = next(oid for oid in ORDER_IDS if ORDERS[oid]["status"] == "shipped")
    client = TestClient(make_app(call=llm))                      # the real model
    r = client.post("/tickets", json={"ticket_id": "T-HAPPY",
                                      "text": f"Where is my order {order_id}? Please track it."})
    assert r.status_code == 200
    assert r.headers.get("X-Request-ID")
    body = r.json()
    assert body["intent"] == "track_order", body["intent"]
    assert body["action"] == "SHARE_STATUS", body["action"]
    assert body["needs_human"] is False
    assert order_id in body["reply"]


def test_garbage_model_goes_to_human():
    client = TestClient(make_app(call=garbage_llm))
    r = client.post("/tickets", json={"ticket_id": "T-G", "text": "Where is my order KRT-100200?"})
    assert r.status_code == 200
    body = r.json()
    assert body["needs_human"] is True
    assert body["action"] == "ESCALATE"


def test_model_down_goes_to_human():
    client = TestClient(make_app(call=broken_llm))
    r = client.post("/tickets", json={"ticket_id": "T-D", "text": "Where is my order KRT-100200?"})
    assert r.status_code == 200
    assert r.json()["needs_human"] is True


API_TESTS = run_tests([test_healthz, test_bad_input_422, test_happy_path,
                       test_garbage_model_goes_to_human, test_model_down_goes_to_human])
'''


def to_source(code):
    lines = code.strip("\n").split("\n")
    return [line + "\n" for line in lines[:-1]] + [lines[-1]]


def main():
    with open(SRC, encoding="utf-8") as f:
        nb = json.load(f)

    filled = set()
    for cell in nb["cells"]:
        if cell["id"] in SOLUTIONS:
            cell["source"] = to_source(SOLUTIONS[cell["id"]])
            cell["outputs"] = []
            cell["execution_count"] = None
            filled.add(cell["id"])

    missing = set(SOLUTIONS) - filled
    assert not missing, f"cells not found in reference notebook: {missing}"
    leftover = [c["id"] for c in nb["cells"]
                if c["cell_type"] == "code" and any("YOUR CODE HERE" in s for s in c["source"])
                and c["id"] not in SOLUTIONS]
    assert not leftover, f"unfilled YOUR CODE HERE cells: {leftover}"

    with open(DST, "w", encoding="utf-8") as f:
        json.dump(nb, f, indent=1, ensure_ascii=False)
    print(f"wrote {DST}: filled {len(filled)} code cells")


if __name__ == "__main__":
    main()
