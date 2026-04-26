from fastapi.testclient import TestClient

from backend.main import app
from backend.models.product import ProductCreate


def test_health_endpoint():
    with TestClient(app) as client:
        response = client.get("/api/health")

        assert response.status_code == 200
        payload = response.json()
        assert payload["status"] == "ok"
        assert "ai_provider" in payload
        assert payload["database"]["connected"] is True
        assert payload["database"]["backend"] in {"mongomock", "mongodb"}
        assert payload["integrations"]["woocommerce"]["mode"] in {"live", "mock", "disabled"}


def test_agent_product_onboarding_endpoint():
    payload = ProductCreate(
        name="Nova Wireless Keyboard",
        sku="NWK-101",
        price=79.0,
        category=None,
        description=None,
        attributes={"connectivity": "Bluetooth", "battery": "90 days"},
        tags=["keyboard", "office"],
        sync_to_woocommerce=False,
    )

    with TestClient(app) as client:
        response = client.post("/api/agent/products/onboard", json=payload.model_dump())

        assert response.status_code == 201
        body = response.json()
        assert body["product"]["sku"] == payload.sku
        assert body["sync_status"]["status"] in {"mocked", "skipped", "synced", "error"}


def test_chat_assistant_fallback_answers_churn_question():
    with TestClient(app) as client:
        response = client.post(
            "/api/chat/message",
            json={"message": "Which customer is at churn risk and what should we do next?"},
        )

        assert response.status_code == 200
        body = response.json()
        assert "Maya Patel" in body["answer"]
        assert "win-back" in body["answer"].lower()
        assert body["context"]["customer_recommendations"][0]["customer"]["name"] == "Maya Patel"


def test_chat_assistant_crm_summary_uses_structured_recommendation():
    with TestClient(app) as client:
        response = client.post(
            "/api/chat/message",
            json={"message": "Summarize the current CRM and tell me the top next action."},
        )

        assert response.status_code == 200
        body = response.json()
        assert "customers" in body["answer"].lower()
        assert "Maya Patel" in body["answer"]
        assert "customer_recommendations" in body["context"]


def test_crm_create_customer_and_order_endpoints():
    customer_payload = {
        "name": "Ariana Moss",
        "email": "ariana@example.com",
        "segment": "growth",
        "status": "active",
    }

    with TestClient(app) as client:
        customer_response = client.post("/api/crm/customers", json=customer_payload)
        assert customer_response.status_code == 201

        customer = customer_response.json()
        order_response = client.post(
            "/api/crm/orders",
            json={
                "customer_id": customer["id"],
                "items": ["Starter Bundle", "Refill Pack"],
                "total": 129.5,
                "status": "completed",
            },
        )

        assert order_response.status_code == 201
        order = order_response.json()
        assert order["customer_id"] == customer["id"]

        insight_response = client.get(f"/api/crm/customers/{customer['id']}/decision")
        assert insight_response.status_code == 200
        assert "recommendation" in insight_response.json()


def test_pim_update_endpoint():
    with TestClient(app) as client:
        products_response = client.get("/api/pim/products")
        product = products_response.json()["items"][0]

        update_response = client.put(
            f"/api/pim/products/{product['id']}",
            json={
                "price": 199.99,
                "tags": ["premium", "updated"],
            },
        )

        assert update_response.status_code == 200
        updated = update_response.json()
        assert updated["price"] == 199.99
        assert updated["tags"] == ["premium", "updated"]
