import copy
import json
import os
import re
import time
import uuid
from datetime import date, timedelta
from typing import Callable, Literal

from dotenv import load_dotenv
from fastapi import FastAPI, Request, Response
from fastapi.encoders import jsonable_encoder
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from openai import (
    APIConnectionError,
    APITimeoutError,
    InternalServerError,
    OpenAI,
    RateLimitError,
)
from pydantic import BaseModel, ConfigDict, Field, ValidationError


load_dotenv()

GROQ_BASE_URL = os.getenv("GROQ_BASE_URL", "https://api.groq.com/openai/v1")
SMALL = "openai/gpt-oss-20b"
LARGE = "openai/gpt-oss-120b"
HTTP_TIMEOUT_S = 30
MAX_TOKENS = 800
TODAY = "2026-12-08"

IN_SCOPE = [
    "cancel_order",
    "change_order",
    "place_order",
    "track_order",
    "check_refund_policy",
    "get_refund",
    "track_refund",
    "change_shipping_address",
    "set_up_shipping_address",
    "delivery_options",
    "delivery_period",
    "check_cancellation_fee",
]
LABELS = IN_SCOPE + ["OTHER"]
AGENT_INTENTS = ["track_order", "cancel_order", "get_refund", "track_refund"]
ACTIONS = [
    "SHARE_STATUS",
    "ASK_ORDER_ID",
    "CANCEL_ORDER",
    "OFFER_RETURN",
    "START_REFUND",
    "ESCALATE",
]

HOLDING_REPLY = (
    "Thanks for writing to Kartly. A colleague is looking at your request "
    "and will reply within 24 hours."
)
ASK_ID_REPLY = (
    "Thanks for writing to Kartly. Please reply with your order id "
    "(it starts with KRT-) so we can help."
)

POLICY = {
    "cancel": (
        "Orders that are placed or packed can be cancelled free of charge. "
        "Shipped or delivered orders cannot be cancelled; offer a return instead."
    ),
    "return": "Items can be returned within 7 days of delivery.",
    "refund": (
        "A refund can be started for a delivered order within 7 days of delivery "
        "if the order amount is Rs 5000 or less and no refund exists yet. "
        "Anything else needs a human."
    ),
    "cancelled_refund": (
        "Cancelled orders are refunded automatically to the original payment method "
        "in 5-7 days."
    ),
    "delivery": "Standard delivery takes 3-6 days after the order is placed.",
}


def days_since(value: str | None) -> int | None:
    if not value:
        return None
    return (date.fromisoformat(TODAY) - date.fromisoformat(value)).days


def build_mock_orders() -> dict[str, dict]:
    statuses = ["placed", "packed", "shipped", "delivered", "cancelled"]
    customers = ["Ananya Reddy", "Kavya Hegde", "Vivaan Rao"]
    cities = ["Coimbatore", "Jaipur", "Hyderabad"]
    items = ["Office chair", "Mixer grinder", "Study table"]
    orders: dict[str, dict] = {}

    for index in range(150):
        status = statuses[index % len(statuses)]
        order_date = date.fromisoformat(TODAY) - timedelta(days=5 + index % 12)
        ship_date = None
        delivery_date = None
        eta = None
        tracking_id = None
        courier = None
        refund = None

        if status in ("shipped", "delivered"):
            ship_date = (order_date + timedelta(days=1)).isoformat()
            eta = (order_date + timedelta(days=5)).isoformat()
            tracking_id = f"TRK{index:09d}"
            courier = "Kartly Express"
        if status == "delivered":
            delivery_date = (order_date + timedelta(days=4)).isoformat()
        if status == "cancelled":
            refund = {
                "status": "processing",
                "amount_inr": 4999 if index % 2 == 0 else 6499,
                "initiated_on": TODAY,
            }

        order_id = f"KRT-{938487 - index:06d}"
        if index == 0:
            order_id = "KRT-938487"
            status = "placed"
            ship_date = None
            delivery_date = None
            eta = None
            tracking_id = None
            courier = None
            refund = None

        orders[order_id] = {
            "customer": customers[index % len(customers)],
            "city": cities[index % len(cities)],
            "item": items[index % len(items)],
            "quantity": 1,
            "amount_inr": 4999 if index % 2 == 0 else 6499,
            "payment_method": "UPI" if index % 3 else "COD",
            "status": status,
            "order_date": order_date.isoformat(),
            "ship_date": ship_date,
            "delivery_date": delivery_date,
            "eta": eta,
            "courier": courier,
            "tracking_id": tracking_id,
            "refund": refund,
        }

    return orders


ORDERS = build_mock_orders()
DB = copy.deepcopy(ORDERS)


def reset_db() -> None:
    DB.clear()
    DB.update(copy.deepcopy(ORDERS))


def get_order(order_id: str) -> dict:
    order = DB.get(order_id)
    if order is None:
        return {"error": "order not found"}
    result = copy.deepcopy(order)
    result["order_id"] = order_id
    result["days_since_delivery"] = days_since(order["delivery_date"])
    return result


def track_shipment(order_id: str) -> dict:
    order = DB.get(order_id)
    if order is None:
        return {"error": "order not found"}
    return {
        "order_id": order_id,
        "status": order["status"],
        "courier": order["courier"],
        "tracking_id": order["tracking_id"],
        "ship_date": order["ship_date"],
        "eta": order["eta"],
        "delivery_date": order["delivery_date"],
    }


def get_refund_status(order_id: str) -> dict:
    order = DB.get(order_id)
    if order is None:
        return {"error": "order not found"}
    return {"order_id": order_id, "refund": copy.deepcopy(order["refund"])}


def get_policy(topic: str) -> dict:
    if topic not in POLICY:
        return {
            "error": f"unknown topic; valid topics are: {', '.join(POLICY)}"
        }
    return {"topic": topic, "policy": POLICY[topic]}


def cancel_order(order_id: str) -> dict:
    order = DB.get(order_id)
    if order is None:
        return {"ok": False, "error": "order not found"}
    if order["status"] not in ("placed", "packed"):
        return {
            "ok": False,
            "error": f"cannot cancel an order that is {order['status']}",
        }
    amount = order["amount_inr"]
    order["status"] = "cancelled"
    order["refund"] = {
        "status": "processing",
        "amount_inr": amount,
        "initiated_on": TODAY,
    }
    return {
        "ok": True,
        "order_id": order_id,
        "status": "cancelled",
        "refund_amount_inr": amount,
    }


def handoff_to_human(reason: str) -> dict:
    return {"ok": True, "queue": "human", "reason": reason}


TOOLS = {
    "get_order": get_order,
    "track_shipment": track_shipment,
    "get_refund_status": get_refund_status,
    "get_policy": get_policy,
    "cancel_order": cancel_order,
    "handoff_to_human": handoff_to_human,
}


ROLE_BLOCK = (
    "Role: You are the intent classifier for Kartly, an Indian online shop's order desk.\n"
    "Content: Read the customer message and choose exactly one label from this list:\n"
    + "\n".join(f"- {label}" for label in LABELS)
    + "\nUse confidence \"low\" when you are unsure, otherwise \"high\".\n"
)
JSON_OUTPUT = (
    "Output: JSON only, with no text before or after it. Keys: \"intent\" "
    "(one label from the list), \"confidence\" (\"high\" or \"low\") and "
    "\"summary\" (at most 15 words).\n"
)


class TicketLabel(BaseModel):
    model_config = ConfigDict(extra="forbid")
    intent: Literal[tuple(LABELS)]
    confidence: Literal["high", "low"]
    summary: str = Field(max_length=120)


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


class AgentResult(BaseModel):
    action: Literal[tuple(ACTIONS)]
    reply: str
    needs_human: bool = False
    decided_by: str = "policy"


def parse_label(raw: str) -> TicketLabel | None:
    try:
        data = json.loads(raw)
    except (json.JSONDecodeError, TypeError):
        return None
    if not isinstance(data, dict):
        return None
    data.pop("reasoning", None)
    try:
        return TicketLabel.model_validate(data)
    except ValidationError:
        return None


def rule_based_intent(text: str) -> str | None:
    value = text.casefold()

    if re.search(
        r"\b(early exit|termination|cancellation) charg(?:e|es)\b|\bcancel(?:lation)? fees?\b",
        value,
    ):
        return "check_cancellation_fee"
    if re.search(r"\brefund\w*|reimburse\w*|rebate|compensation|restitution\b|\bmoney\s+back\b", value):
        if re.search(r"\b(policy|eligible|eligibility|what cases|how many days|take to)\b", value):
            return "check_refund_policy"
        if re.search(r"\b(status|processed|processing|track|wait|received|updates?|news)\b", value):
            return "track_refund"
        return "get_refund"
    if re.search(r"\b(shipping|delivery) (?:methods?|options?)\b", value):
        return "delivery_options"
    if re.search(r"\baddress\b", value):
        if re.search(r"\b(updat\w*|edit\w*|chang\w*|correct\w*|wrong|modif\w*)\b", value):
            return "change_shipping_address"
        if re.search(r"\b(set|submit|add|another|secondary|new)\b", value):
            return "set_up_shipping_address"
    if re.search(r"\b(cancel\w*|no longer want)\b", value) and re.search(r"\b(order|purchase)\b", value):
        return "cancel_order"
    if re.search(r"\bkrt-\d{6}\b", value) and re.search(r"\b(status|track\w*|where|eta|arriv\w*)\b", value):
        return "track_order"
    if re.search(r"\b(order|purchase)\b", value) and re.search(r"\b(modif\w*|chang\w*|add\w*|delet\w*|remov\w*)\b", value):
        return "change_order"
    if re.search(r"\b(how soon|how long|when will|when can|delivery time|arriv\w*)\b", value):
        return "delivery_period"
    if re.search(r"\b(shop|buy|purchase|place an order|order some)\b", value):
        return "place_order"
    if re.search(r"\b(sign.?up|registration|profile|account|pin|password|bill|invoice|customer service)\b", value):
        return "OTHER"
    return None


def groq_call(messages: list[dict], model: str = SMALL, **kwargs) -> dict:
    api_key = os.getenv("GROQ_API_KEY")
    if not api_key:
        raise RuntimeError("GROQ_API_KEY is not configured")

    client = OpenAI(
        base_url=GROQ_BASE_URL,
        api_key=api_key,
        max_retries=0,
        timeout=HTTP_TIMEOUT_S,
    )
    retryable = (
        RateLimitError,
        APITimeoutError,
        APIConnectionError,
        InternalServerError,
    )

    last_error: Exception | None = None
    for attempt in range(3):
        try:
            response = client.chat.completions.create(
                model=model,
                messages=messages,
                temperature=0,
                max_tokens=kwargs.get("max_tokens", MAX_TOKENS),
                response_format={"type": "json_object"},
                extra_body={"reasoning_effort": "low"},
            )
            usage = response.usage
            return {
                "content": response.choices[0].message.content or "",
                "model": model,
                "prompt_tokens": usage.prompt_tokens if usage else 0,
                "completion_tokens": usage.completion_tokens if usage else 0,
                "tokens": (usage.total_tokens if usage else 0),
                "latency_ms": 0.0,
                "cached": False,
            }
        except retryable as err:
            last_error = err
            if attempt == 2:
                raise
            time.sleep(min(20, 2 ** (attempt + 1)))
    if last_error:
        raise last_error
    raise RuntimeError("Groq call failed")


def classify(text: str, model: str = SMALL, call: Callable | None = None) -> dict:
    caller = call or groq_call
    result = {
        "intent": "OTHER",
        "confidence": "low",
        "summary": "",
        "valid": False,
        "needs_human": True,
        "decided_by": "fallback: no answer",
    }
    try:
        reply = caller(
            [{"role": "system", "content": ROLE_BLOCK + JSON_OUTPUT},
             {"role": "user", "content": text}],
            model=model,
        )
    except Exception as err:
        result["decided_by"] = f"fallback: {type(err).__name__}"
        return result

    label = parse_label(reply["content"])
    rule_intent = rule_based_intent(text)
    if label is None:
        if rule_intent is not None:
            result.update(
                intent=rule_intent,
                confidence="high",
                valid=True,
                needs_human=rule_intent == "OTHER",
                decided_by="hybrid: intent rules",
            )
        else:
            result["decided_by"] = "fallback: invalid AI answer"
        return result

    intent = rule_intent or label.intent
    confidence = "high" if rule_intent is not None else label.confidence
    result.update(
        intent=intent,
        confidence=confidence,
        summary=label.summary,
        valid=True,
        needs_human=intent == "OTHER" or confidence == "low",
        decided_by="hybrid: intent rules" if rule_intent is not None else "ai",
    )
    return result


def refund_allowed(order: dict) -> bool:
    return (
        order["status"] == "delivered"
        and order["refund"] is None
        and order["amount_inr"] <= 5000
        and order["days_since_delivery"] is not None
        and order["days_since_delivery"] <= 7
    )


def resolve_agent(ticket_text: str, intent: str) -> AgentResult:
    match = re.search(r"\bKRT-\d{6}\b", ticket_text, re.IGNORECASE)
    if not match:
        return AgentResult(action="ASK_ORDER_ID", reply=ASK_ID_REPLY)

    order_id = match.group(0)
    order = get_order(order_id)
    if "error" in order:
        return AgentResult(action="ASK_ORDER_ID", reply=ASK_ID_REPLY)

    status = order["status"]
    if intent in ("track_order", "track_refund"):
        action = "SHARE_STATUS"
    elif intent == "cancel_order":
        if status in ("placed", "packed"):
            result = cancel_order(order_id)
            action = "CANCEL_ORDER" if result.get("ok") else "ESCALATE"
        elif status == "shipped" or (
            status == "delivered"
            and order["days_since_delivery"] is not None
            and order["days_since_delivery"] <= 7
        ):
            action = "OFFER_RETURN"
        elif status == "cancelled":
            action = "SHARE_STATUS"
        else:
            action = "ESCALATE"
    elif intent == "get_refund":
        if order["refund"] is not None:
            action = "SHARE_STATUS"
        elif refund_allowed(order):
            action = "START_REFUND"
        else:
            action = "ESCALATE"
    else:
        action = "ESCALATE"

    if action == "SHARE_STATUS" and intent == "track_refund":
        refund = order["refund"]
        reply = (
            f"The refund status for order {order_id} is {refund['status']}."
            if refund
            else f"No refund is recorded for order {order_id}."
        )
    elif action == "SHARE_STATUS":
        reply = f"Order {order_id} is currently {status}."
    elif action == "CANCEL_ORDER":
        reply = f"Order {order_id} has been cancelled."
    elif action == "OFFER_RETURN":
        reply = f"Order {order_id} is currently {status}. We can help with return options."
    elif action == "START_REFUND":
        reply = f"Order {order_id} meets the refund conditions; the refund request can be started."
    else:
        reply = HOLDING_REPLY

    return AgentResult(
        action=action,
        reply=reply,
        needs_human=action == "ESCALATE",
    )


def make_app(call: Callable | None = None) -> FastAPI:
    app = FastAPI(
        title="TicketSense",
        description="Kartly support-ticket classification and mock order resolution",
        version="1.0",
    )

    @app.exception_handler(RequestValidationError)
    async def rejected(request: Request, err: RequestValidationError):
        request_id = uuid.uuid4().hex[:8]
        return JSONResponse(
            status_code=422,
            headers={"X-Request-ID": request_id},
            content={
                "request_id": request_id,
                "detail": jsonable_encoder(err.errors()),
            },
        )

    @app.get("/healthz")
    def healthz():
        return {"status": "ok"}

    @app.post("/tickets", response_model=TicketOut)
    def create_ticket(body: TicketIn, response: Response):
        request_id = uuid.uuid4().hex[:8]
        response.headers["X-Request-ID"] = request_id

        try:
            label = classify(body.text, SMALL, call=call)
            intent = label["intent"]
            if intent in AGENT_INTENTS and not label["needs_human"]:
                result = resolve_agent(body.text, intent)
            else:
                result = AgentResult(action="ESCALATE", reply=HOLDING_REPLY, needs_human=True)
        except Exception:
            intent = "OTHER"
            result = AgentResult(action="ESCALATE", reply=HOLDING_REPLY, needs_human=True)

        return TicketOut(
            request_id=request_id,
            intent=intent,
            action=result.action,
            reply=result.reply,
            needs_human=result.needs_human,
        )

    return app


app = make_app()
