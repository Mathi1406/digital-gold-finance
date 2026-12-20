import os
from decimal import Decimal
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_dg_ext.db"
os.environ["ENVIRONMENT"] = "development"

from app.core.database import Base, get_db
from app.digital_gold_app import app
from app.seed.run_seed import seed_database

dg_engine = create_engine("sqlite:///./test_dg_ext.db", connect_args={"check_same_thread": False})
DGSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=dg_engine)


def override_get_db():
    db = DGSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


def login_as(client: TestClient, email: str, password: str = "Demo@1234") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    return {"Authorization": f"Bearer {resp.json()['access_token']}"}


@pytest.fixture(scope="module")
def dg_client():
    Base.metadata.create_all(bind=dg_engine)
    db = DGSessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield TestClient(app)
    dg_engine.dispose()
    try:
        if os.path.exists("test_dg_ext.db"):
            os.remove("test_dg_ext.db")
    except PermissionError:
        pass


def test_buy_sell_profit_and_100_percent_sell(dg_client):
    headers = login_as(dg_client, "admin@demo.com")

    # 1. Create a fresh 22K gold account
    acc = dg_client.post(
        "/api/v1/gold-accounts",
        json={"customer_id": 1, "gold_purity": "22K", "opening_balance": "0.0000"},
        headers=headers,
    ).json()
    acc_id = acc["id"]

    # 2. Check purity tiers (18K, 22K, 24K)
    tiers = dg_client.get("/api/v1/digital-gold/tiers", headers=headers)
    assert tiers.status_code == 200
    assert {t["purity"] for t in tiers.json()} == {"18K", "22K", "24K"}

    # 3. Buy 2.0000 g at active 22K rate
    buy = dg_client.post(
        "/api/v1/digital-gold/buy",
        json={"gold_account_id": acc_id, "grams": "2.0000"},
        headers=headers,
    )
    assert buy.status_code == 201
    assert Decimal(buy.json()["making_charges"]) > Decimal("0")
    assert Decimal(buy.json()["wastage_charges"]) > Decimal("0")

    # 4. Raise 22K demo gold rate by +500/g
    dg_client.post(
        "/api/v1/gold-rates",
        json={"metal_type": "Gold", "purity": "22K", "rate_per_gram": "12500.00", "status": "Active"},
        headers=headers,
    )

    # 5. Sell 100% of holdings -> profit must be positive
    sell = dg_client.post(
        "/api/v1/digital-gold/sell",
        json={"gold_account_id": acc_id, "sell_all": True},
        headers=headers,
    )
    assert sell.status_code == 201
    assert Decimal(sell.json()["grams"]) == Decimal("2.0000")
    assert Decimal(sell.json()["realized_profit"]) > Decimal("0")


def test_company_policy_flags_delivery_and_loans(dg_client):
    headers = login_as(dg_client, "admin@demo.com")

    acc = dg_client.post(
        "/api/v1/gold-accounts",
        json={"customer_id": 1, "gold_purity": "24K", "opening_balance": "5.0000"},
        headers=headers,
    ).json()
    acc_id = acc["id"]

    # Disable both policies
    dg_client.put(
        "/api/v1/digital-gold/policy",
        json={"allow_physical_delivery": False, "allow_gold_collateral_loans": False},
        headers=headers,
    )
    assert dg_client.post(
        "/api/v1/digital-gold/delivery",
        json={"gold_account_id": acc_id, "grams": "1.0", "delivery_address": "10 Anna Salai, Chennai"},
        headers=headers,
    ).status_code == 403
    assert dg_client.post(
        "/api/v1/digital-gold/loans",
        json={"gold_account_id": acc_id, "collateral_grams": "2.0", "tenure_months": 12},
        headers=headers,
    ).status_code == 403

    # Enable both policies
    dg_client.put(
        "/api/v1/digital-gold/policy",
        json={"allow_physical_delivery": True, "allow_gold_collateral_loans": True},
        headers=headers,
    )
    dlv = dg_client.post(
        "/api/v1/digital-gold/delivery",
        json={"gold_account_id": acc_id, "grams": "1.0", "delivery_address": "10 Anna Salai, Chennai"},
        headers=headers,
    )
    assert dlv.status_code == 201
    assert Decimal(dlv.json()["service_charge"]) > Decimal("0")

    loan = dg_client.post(
        "/api/v1/digital-gold/loans",
        json={"gold_account_id": acc_id, "collateral_grams": "2.0", "tenure_months": 12},
        headers=headers,
    )
    assert loan.status_code == 201
    assert Decimal(loan.json()["loan_amount_inr"]) > Decimal("0")
