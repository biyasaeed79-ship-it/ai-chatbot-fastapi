"""
The 11:47 Agent — an all-in-one customer-service + CEO agent for small businesses.

A FastAPI service that answers customer chats (prices, bookings, orders),
keeps live stock that drops as orders come in, confirms payments, tracks
dispatch, and lets the owner ask for live numbers ("how much stock?",
"today's orders?", "payments received?").

This is a working demo with in-memory sample data. A production install
connects the same logic to a business's real WhatsApp / Instagram / website,
calendar, payment gateway and courier tracking.
"""

from __future__ import annotations

import itertools
import re
from datetime import datetime, timezone

from fastapi import FastAPI, HTTPException
from pydantic import BaseModel, Field

app = FastAPI(
    title="The 11:47 Agent",
    description="All-in-one customer-service + CEO agent for businesses that sell by chat.",
    version="1.0.0",
)

# ---------------------------------------------------------------------------
# Sample business data (a real install loads the client's own catalogue)
# ---------------------------------------------------------------------------

SERVICES = {
    "haircut": 1500,
    "facial": 4500,
    "manicure": 2500,
    "hair color": 8000,
    "bridal makeup": 25000,
}

PRODUCTS = {
    "argan hair oil": {"price": 1800, "stock": 12},
    "keratin mask": {"price": 2400, "stock": 7},
    "silk scrunchie set": {"price": 650, "stock": 0},  # sold out on purpose
}

SLOTS = ["Today 4:00 PM", "Today 6:30 PM", "Tomorrow 1:00 PM", "Tomorrow 3:30 PM"]

_orders: list[dict] = []
_leads: list[dict] = []
_order_ids = itertools.count(1001)


# ---------------------------------------------------------------------------
# Schemas
# ---------------------------------------------------------------------------

class ChatMessage(BaseModel):
    channel: str = Field(default="whatsapp", examples=["whatsapp", "instagram", "website"])
    customer: str = "Guest"
    text: str


class ChatReply(BaseModel):
    reply: str
    intent: str
    needs_human: bool = False
    data: dict = {}


class OrderRequest(BaseModel):
    product: str
    quantity: int = 1
    customer: str = "Guest"
    phone: str | None = None


class PaymentConfirmation(BaseModel):
    order_id: int
    method: str = "bank transfer"  # or "cod"


# ---------------------------------------------------------------------------
# Intent handling
# ---------------------------------------------------------------------------

ANGRY_WORDS = ("angry", "terrible", "worst", "refund", "complaint", "rude", "disappointed")


def detect_intent(text: str) -> str:
    t = text.lower()
    if any(w in t for w in ANGRY_WORDS):
        return "complaint"
    if "stock" in t or "left" in t or "available" in t:
        return "stock_question"
    if any(s in t for s in SERVICES) and ("price" in t or "cost" in t or "how much" in t):
        return "price_question"
    if "book" in t or "appointment" in t or "slot" in t:
        return "booking"
    if "order" in t or "buy" in t:
        return "order"
    if "price" in t or "how much" in t:
        return "price_question"
    return "general"


def find_service(text: str) -> str | None:
    t = text.lower()
    return next((s for s in SERVICES if s in t), None)


def find_product(text: str) -> str | None:
    t = text.lower()
    return next((p for p in PRODUCTS if p in t), None)


# ---------------------------------------------------------------------------
# Customer-facing chat
# ---------------------------------------------------------------------------

@app.post("/chat", response_model=ChatReply)
def chat(msg: ChatMessage) -> ChatReply:
    """One entry point for every channel: WhatsApp, Instagram, website."""
    intent = detect_intent(msg.text)

    if intent == "complaint":
        _leads.append({"customer": msg.customer, "channel": msg.channel,
                       "status": "needs_human", "text": msg.text})
        return ChatReply(
            reply="I'm really sorry about that — I've alerted the manager right "
                  "away and someone will personally follow up with you shortly.",
            intent=intent, needs_human=True)

    if intent == "price_question":
        service = find_service(msg.text)
        if service:
            return ChatReply(
                reply=f"Our {service} is PKR {SERVICES[service]:,}. "
                      f"Want me to book you a slot? I have {SLOTS[0]} or {SLOTS[2]}.",
                intent=intent, data={"service": service, "price": SERVICES[service]})
        menu = ", ".join(f"{s} PKR {p:,}" for s, p in SERVICES.items())
        return ChatReply(reply=f"Here are our prices: {menu}. Which one are you interested in?",
                         intent=intent)

    if intent == "booking":
        service = find_service(msg.text) or "appointment"
        return ChatReply(
            reply=f"Sure! For your {service}, these slots are open: "
                  + ", ".join(SLOTS) + ". Which suits you? I'll just need your name and number.",
            intent=intent, data={"slots": SLOTS})

    if intent == "stock_question":
        product = find_product(msg.text)
        if product:
            stock = PRODUCTS[product]["stock"]
            if stock == 0:
                return ChatReply(
                    reply=f"Sorry, the {product} is sold out right now. "
                          "Want me to add you to the waitlist and message you when it's back?",
                    intent=intent, data={"product": product, "stock": 0})
            return ChatReply(
                reply=f"Yes! We have {stock} of the {product} left at "
                      f"PKR {PRODUCTS[product]['price']:,}. Shall I reserve one for you?",
                intent=intent, data={"product": product, "stock": stock})

    if intent == "order":
        product = find_product(msg.text)
        if product:
            return place_order(OrderRequest(product=product, customer=msg.customer))
        return ChatReply(reply="Of course — which product would you like to order?",
                         intent=intent)

    return ChatReply(
        reply="Hi! I can help with prices, bookings and orders — even at 11:47 PM. "
              "What are you looking for?",
        intent=intent)


# ---------------------------------------------------------------------------
# Orders, stock, payments, dispatch
# ---------------------------------------------------------------------------

@app.post("/orders")
def place_order(req: OrderRequest) -> ChatReply:
    product = req.product.lower()
    if product not in PRODUCTS:
        raise HTTPException(404, f"Unknown product: {req.product}")
    item = PRODUCTS[product]
    if item["stock"] < req.quantity:
        _leads.append({"customer": req.customer, "status": "waitlist", "product": product})
        return ChatReply(
            reply=f"Sorry, {product} is out of stock. I've added you to the waitlist.",
            intent="order", data={"stock": item["stock"]})

    item["stock"] -= req.quantity  # live stock drops as orders come in
    order = {
        "id": next(_order_ids),
        "product": product,
        "quantity": req.quantity,
        "total": item["price"] * req.quantity,
        "customer": req.customer,
        "phone": req.phone,
        "payment": "pending",
        "dispatch": "not_dispatched",
        "created_at": datetime.now(timezone.utc).isoformat(),
    }
    _orders.append(order)
    return ChatReply(
        reply=f"Order confirmed! {req.quantity} x {product} = PKR {order['total']:,}. "
              f"Order #{order['id']}. You can pay by bank transfer or cash on delivery.",
        intent="order", data={"order": order, "stock_left": item["stock"]})


@app.post("/payments/confirm")
def confirm_payment(req: PaymentConfirmation) -> dict:
    order = next((o for o in _orders if o["id"] == req.order_id), None)
    if order is None:
        raise HTTPException(404, "Order not found")
    order["payment"] = "received"
    order["payment_method"] = req.method
    order["dispatch"] = "dispatched"
    order["tracking_id"] = f"TCS-{order['id']}-PK"  # real install: courier API
    return {"order": order,
            "message": f"Payment received. Order #{order['id']} dispatched, "
                       f"tracking {order['tracking_id']}."}


# ---------------------------------------------------------------------------
# CEO / owner side — ask the business anything
# ---------------------------------------------------------------------------

@app.get("/ceo/ask")
def ceo_ask(q: str) -> dict:
    """Owner asks in plain words; the agent answers from live numbers."""
    t = q.lower()
    if "stock" in t:
        lines = [f"{name}: {p['stock']} left" + (" (SOLD OUT)" if p["stock"] == 0 else "")
                 for name, p in PRODUCTS.items()]
        return {"answer": "Current stock — " + "; ".join(lines)}
    if "payment" in t or "revenue" in t or "earned" in t:
        received = sum(o["total"] for o in _orders if o["payment"] == "received")
        pending = sum(o["total"] for o in _orders if o["payment"] == "pending")
        return {"answer": f"Payments received: PKR {received:,}. Pending: PKR {pending:,}.",
                "received": received, "pending": pending}
    if "dispatch" in t or "shipped" in t:
        shipped = [o for o in _orders if o["dispatch"] == "dispatched"]
        return {"answer": f"{len(shipped)} order(s) dispatched.",
                "orders": [o["id"] for o in shipped]}
    if "order" in t:
        return {"answer": f"{len(_orders)} order(s) so far, "
                          f"worth PKR {sum(o['total'] for o in _orders):,}.",
                "orders": _orders}
    return {"answer": "Ask me about stock, orders, payments or dispatch."}


@app.get("/ceo/dashboard")
def ceo_dashboard() -> dict:
    return {
        "orders": len(_orders),
        "revenue_confirmed": sum(o["total"] for o in _orders if o["payment"] == "received"),
        "dispatched": sum(1 for o in _orders if o["dispatch"] == "dispatched"),
        "stock": {name: p["stock"] for name, p in PRODUCTS.items()},
        "leads_needing_human": sum(1 for l in _leads if l["status"] == "needs_human"),
        "waitlist": sum(1 for l in _leads if l["status"] == "waitlist"),
    }


@app.get("/")
def root() -> dict:
    return {"agent": "The 11:47 Agent",
            "tagline": "Replies at 11:47 PM. Nobody is awake.",
            "docs": "/docs"}
