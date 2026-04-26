# AI CRM + PIM Platform

This repository is a runnable full-stack CRM + PIM system with:

- FastAPI backend
- React + Vite frontend
- CRM customers, orders, insights, and decision suggestions
- PIM product creation, update, indexing, and semantic search
- AI assistant chat
- AI agent product onboarding workflow
- Optional WooCommerce sync with a deterministic demo mock when credentials are absent

## What is implemented

### CRM

- List, create, and inspect customers
- List and create orders
- Customer insight generation
- Decision suggestion engine for next-best action

### PIM

- List, create, inspect, and update products
- Product embeddings stored for semantic search
- AI-assisted product description and category support

### AI features

- `POST /api/chat/message` for assistant chat
- `POST /api/agent/products/onboard` for automated onboarding
- `POST /api/search/products` for semantic search

### Runtime safeguards

- Local default MongoDB host is `mongodb://localhost:27017`
- Docker overrides still point the backend at the `mongo` service
- If MongoDB is unavailable and `ALLOW_MOCK_DB_FALLBACK=true`, the app falls back to `mongomock`
- `GET /api/health` and `GET /api/health/ready` expose database mode, integration mode, and readiness

## Project structure

```text
backend/       FastAPI app, routes, services, models, integrations
database/      MongoDB connection and fallback handling
embeddings/    Vector storage and similarity search
frontend/      React dashboard
tests/         API and workflow coverage
```

## Environment

Copy `.env.example` to `.env` and set values as needed.

Important values:

- `MONGO_URL`: local MongoDB connection string
- `USE_MOCK_DB`: force `mongomock`
- `ALLOW_MOCK_DB_FALLBACK`: graceful fallback when MongoDB is down
- `DEMO_MODE`: seeds demo data and enables mocked WooCommerce sync
- `GROQ_API_KEY`: optional live LLM provider key
- `WOOCOMMERCE_*`: optional live WooCommerce credentials

## Local development

### Backend

```powershell
python -m venv .venv
.\.venv\Scripts\activate
pip install -r backend/requirements.txt
.\.venv\Scripts\python.exe -m uvicorn backend.main:app --reload
```

Backend URLs:

- API docs: `http://localhost:8000/docs`
- Health: `http://localhost:8000/api/health`
- Readiness: `http://localhost:8000/api/health/ready`

### Frontend

```powershell
cd frontend
npm install
npm run dev
```

Frontend URL:

- Dashboard: `http://localhost:5173`

The Vite dev server proxies `/api` to `http://localhost:8000`.

## Docker

```powershell
docker compose up --build
```

Docker URLs:

- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`

## Main API endpoints

- `GET /api/health`
- `GET /api/health/ready`
- `GET /api/crm/customers`
- `POST /api/crm/customers`
- `GET /api/crm/customers/{customer_id}`
- `GET /api/crm/customers/{customer_id}/insight`
- `GET /api/crm/customers/{customer_id}/decision`
- `GET /api/crm/orders`
- `POST /api/crm/orders`
- `GET /api/pim/products`
- `GET /api/pim/products/{product_id}`
- `POST /api/pim/products`
- `PUT /api/pim/products/{product_id}`
- `POST /api/chat/message`
- `POST /api/search/products`
- `POST /api/agent/products/onboard`

## Tests

```powershell
.\.venv\Scripts\python.exe -m pytest -q
```

The test suite uses a mock database and resets demo data between runs.
“Summarize the current CRM and tell me the top next action.” “Which customer is at churn risk and what should we do next?”