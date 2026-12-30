# The 11:47 Agent 🌙

**Replies at 11:47 PM. Nobody is awake.**

An all-in-one **customer-service + CEO agent** for small businesses that get
inquiries, bookings and orders by chat — salons, clinics, gyms, restaurants,
shops and similar. Built with **Python + FastAPI**.

Most small businesses lose customers after hours: a customer messages at
11:47 PM asking a price, nobody replies, and by morning they have booked
someone else. This agent answers instantly, and gives the owner a live view
of the whole business.

![Demo](docs/demo-cover.jpg)

## What it does

### Customer side
- Human-like replies on any channel (WhatsApp, Instagram, website) through
  one `/chat` endpoint
- Answers price questions from the business's real price list
- Offers open booking slots
- Takes product orders and confirms them with an order number
- Sold-out handling: apologises, offers alternatives, captures a waitlist lead
- Angry/complaint messages are escalated to a human manager — the agent
  never argues and never invents prices, discounts or availability

### CEO / owner side
- **Live stock** that drops automatically as orders come in
- Orders, payments received vs pending, dispatch status with tracking IDs
- Ask in plain words: `GET /ceo/ask?q=how much stock do we have?`
- One-call dashboard: `GET /ceo/dashboard`

It can be sold as one system or in modules (customer service, bookings &
orders, stock control, payments, dispatch tracking, CEO dashboard).

## Run it

```bash
pip install -r requirements.txt
uvicorn app.main:app --reload
```

Then open http://127.0.0.1:8000/docs for the interactive API docs.

Try it:

```bash
# Customer asks a price at 11:47 PM
curl -X POST localhost:8000/chat -H 'Content-Type: application/json' \
  -d '{"channel":"whatsapp","text":"how much is a hair color?"}'

# Customer orders — watch the stock drop
curl -X POST localhost:8000/orders -H 'Content-Type: application/json' \
  -d '{"product":"argan hair oil","quantity":2}'

# Owner asks the business anything
curl 'localhost:8000/ceo/ask?q=payments received?'
curl localhost:8000/ceo/dashboard
```

## Tests

```bash
pip install -r requirements-dev.txt
pytest -q
```

6 tests cover price answers, booking slots, complaint escalation to a human,
stock dropping on orders, sold-out waitlisting, payment confirmation +
dispatch, and the CEO question endpoint.

## Project structure

```
app/main.py        FastAPI app: chat intents, orders, stock, payments, CEO API
tests/test_agent.py
docs/              demo cover + brand character
```

## Honest status

This repo is the working demo core with in-memory sample data. A production
install connects the same logic to a client's real WhatsApp/Instagram/website,
calendar, payment gateway (for verified payment confirmation) and courier
tracking (e.g. TCS), with the client's own catalogue loaded in.

## Brand

The agent's representative character, used across its social channels:

![Character](docs/character.png)
