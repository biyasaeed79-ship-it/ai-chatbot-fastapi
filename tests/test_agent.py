from fastapi.testclient import TestClient

from app.main import PRODUCTS, app

client = TestClient(app)


def test_price_question():
    r = client.post("/chat", json={"text": "how much is a hair color?"})
    assert r.status_code == 200
    assert "8,000" in r.json()["reply"]


def test_booking_offers_slots():
    r = client.post("/chat", json={"text": "I want to book a facial"})
    assert r.json()["intent"] == "booking"
    assert r.json()["data"]["slots"]


def test_complaint_goes_to_human():
    r = client.post("/chat", json={"text": "this is terrible, I want a refund"})
    assert r.json()["needs_human"] is True


def test_order_drops_stock_and_sold_out_waitlists():
    before = PRODUCTS["argan hair oil"]["stock"]
    r = client.post("/orders", json={"product": "argan hair oil", "quantity": 2})
    assert r.json()["data"]["stock_left"] == before - 2

    r = client.post("/orders", json={"product": "silk scrunchie set"})
    assert "out of stock" in r.json()["reply"]


def test_payment_confirms_and_dispatches():
    order = client.post("/orders", json={"product": "keratin mask"}).json()["data"]["order"]
    r = client.post("/payments/confirm", json={"order_id": order["id"]})
    assert r.json()["order"]["payment"] == "received"
    assert r.json()["order"]["dispatch"] == "dispatched"
    assert r.json()["order"]["tracking_id"]


def test_ceo_ask_stock_and_payments():
    assert "stock" in client.get("/ceo/ask", params={"q": "how much stock?"}).json()["answer"].lower()
    assert "received" in client.get("/ceo/ask", params={"q": "payments received?"}).json()["answer"].lower()
