from decimal import Decimal
from tests.conftest import login_as


def test_authentication_and_me(client):
    bad = client.post("/api/v1/auth/login", json={"email": "admin@demo.com", "password": "wrong"})
    assert bad.status_code == 401

    headers = login_as(client, "admin@demo.com")
    me = client.get("/api/v1/auth/me", headers=headers)
    assert me.status_code == 200
    assert me.json()["role_name"] == "Super Admin"


def test_rbac_and_customer_isolation(client):
    cust_headers = login_as(client, "customer@demo.com")
    # Customer cannot create another customer
    resp = client.post(
        "/api/v1/customers",
        json={"full_name": "Test User", "mobile_number": "+91-9800099999", "email": "testx@example.com"},
        headers=cust_headers,
    )
    assert resp.status_code == 403

    # Customer cannot access another customer's profile (id=2)
    other = client.get("/api/v1/customers/2", headers=cust_headers)
    assert other.status_code == 403

    # Customer can access own list (only 1 record)
    own_list = client.get("/api/v1/customers", headers=cust_headers)
    assert own_list.status_code == 200
    assert own_list.json()["total"] == 1

    # Finance staff cannot create products
    fin_headers = login_as(client, "finance@demo.com")
    prod_deny = client.post(
        "/api/v1/products",
        json={
            "name": "Unauthorized Ring",
            "category": "Gold Rings",
            "purity": "22K",
            "gross_weight": "5.0",
            "net_weight": "5.0",
        },
        headers=fin_headers,
    )
    assert prod_deny.status_code == 403


def test_customer_crud_and_csv_export(client):
    headers = login_as(client, "operations@demo.com")
    create_resp = client.post(
        "/api/v1/customers",
        json={
            "full_name": "Meenakshi Sundaram",
            "mobile_number": "+91-9800088888",
            "email": "meenakshi.test@example.com",
            "city": "Madurai",
            "state": "Tamil Nadu",
            "kyc_status": "Verified",
        },
        headers=headers,
    )
    assert create_resp.status_code == 201
    cid = create_resp.json()["id"]
    assert create_resp.json()["customer_code"].startswith("CUST-")

    upd = client.put(f"/api/v1/customers/{cid}", json={"city": "Chennai"}, headers=headers)
    assert upd.status_code == 200
    assert upd.json()["city"] == "Chennai"

    csv_resp = client.get("/api/v1/customers/export/csv", headers=headers)
    assert csv_resp.status_code == 200
    assert "text/csv" in csv_resp.headers["content-type"]


def test_gold_account_purchase_idempotency_and_redemption(client):
    admin_headers = login_as(client, "admin@demo.com")

    # Create a fresh gold account for customer 1
    acc_resp = client.post(
        "/api/v1/gold-accounts",
        json={"customer_id": 1, "gold_purity": "22K", "opening_balance": "1.0000"},
        headers=admin_headers,
    )
    assert acc_resp.status_code == 201
    acc_id = acc_resp.json()["id"]
    assert Decimal(acc_resp.json()["current_balance"]) == Decimal("1.0000")

    # Purchase order: 2.0000 g at 22K rate (12,000/g) + 3% GST = 24,720.00
    ord_resp = client.post(
        "/api/v1/orders",
        json={
            "customer_id": 1,
            "gold_account_id": acc_id,
            "order_type": "Digital Gold Purchase",
            "gold_purity": "22K",
            "gold_weight": "2.0000",
        },
        headers=admin_headers,
    )
    assert ord_resp.status_code == 201
    ord_data = ord_resp.json()
    assert Decimal(ord_data["total_amount"]) == Decimal("24720.00")

    # Create payment with idempotency_key
    pay_resp1 = client.post(
        "/api/v1/payments",
        json={
            "customer_id": 1,
            "order_id": ord_data["id"],
            "gold_account_id": acc_id,
            "payment_amount": "24720.00",
            "payment_method": "UPI (simulated)",
            "idempotency_key": "IDEMP-TEST-001",
        },
        headers=admin_headers,
    )
    assert pay_resp1.status_code == 201
    pay_id = pay_resp1.json()["id"]

    # Duplicate payment with same idempotency_key returns same payment
    pay_resp2 = client.post(
        "/api/v1/payments",
        json={
            "customer_id": 1,
            "order_id": ord_data["id"],
            "gold_account_id": acc_id,
            "payment_amount": "24720.00",
            "payment_method": "UPI (simulated)",
            "idempotency_key": "IDEMP-TEST-001",
        },
        headers=admin_headers,
    )
    assert pay_resp2.json()["id"] == pay_id

    # Simulate success twice -> gold credited ONLY ONCE (1.0 + 2.0 = 3.0 g)
    s1 = client.post(f"/api/v1/payments/{pay_id}/simulate-success", headers=admin_headers)
    assert s1.status_code == 200
    s2 = client.post(f"/api/v1/payments/{pay_id}/simulate-success", headers=admin_headers)
    assert s2.status_code == 200

    acc_after = client.get(f"/api/v1/gold-accounts/{acc_id}", headers=admin_headers)
    assert Decimal(acc_after.json()["current_balance"]) == Decimal("3.0000")

    # Prevent negative gold balance on redemption
    bad_redeem = client.post(
        "/api/v1/orders",
        json={
            "customer_id": 1,
            "gold_account_id": acc_id,
            "order_type": "Gold Redemption",
            "gold_purity": "22K",
            "gold_weight": "10.0000",
        },
        headers=admin_headers,
    )
    assert bad_redeem.status_code == 400

    # Valid redemption of 1.5 g -> balance becomes 1.5 g
    good_redeem = client.post(
        "/api/v1/orders",
        json={
            "customer_id": 1,
            "gold_account_id": acc_id,
            "order_type": "Gold Redemption",
            "gold_purity": "22K",
            "gold_weight": "1.5000",
        },
        headers=admin_headers,
    )
    assert good_redeem.status_code == 201
    confirm_redeem = client.post(f"/api/v1/orders/{good_redeem.json()['id']}/confirm", headers=admin_headers)
    assert confirm_redeem.status_code == 200
    assert confirm_redeem.json()["order_status"] == "Completed"

    acc_final = client.get(f"/api/v1/gold-accounts/{acc_id}", headers=admin_headers)
    assert Decimal(acc_final.json()["current_balance"]) == Decimal("1.5000")


def test_payment_failure_handling_and_gold_rate_update(client):
    admin_headers = login_as(client, "admin@demo.com")
    pay = client.post(
        "/api/v1/payments",
        json={
            "customer_id": 1,
            "payment_amount": "5000.00",
            "payment_method": "Card (simulated)",
        },
        headers=admin_headers,
    ).json()
    fail_resp = client.post(f"/api/v1/payments/{pay['id']}/simulate-failure", headers=admin_headers)
    assert fail_resp.status_code == 200
    assert fail_resp.json()["payment_status"] == "Failed"

    # Update demo gold rate
    rate_resp = client.post(
        "/api/v1/gold-rates",
        json={"metal_type": "Gold", "purity": "22K", "rate_per_gram": "12150.00", "status": "Active"},
        headers=admin_headers,
    )
    assert rate_resp.status_code == 201
    assert Decimal(rate_resp.json()["rate_per_gram"]) == Decimal("12150.00")


def test_scheme_enrolment_instalment_and_reports(client):
    headers = login_as(client, "admin@demo.com")
    enr = client.post(
        "/api/v1/schemes/1/enrolments",
        json={"customer_id": 1, "instalment_amount": "5000.00", "pay_initial_instalment": True},
        headers=headers,
    )
    assert enr.status_code == 201
    enr_id = enr.json()["id"]
    assert enr.json()["paid_instalments"] == 1

    inst = client.post(
        f"/api/v1/schemes/enrolments/{enr_id}/instalments",
        json={"amount": "5000.00", "payment_method": "UPI (simulated)"},
        headers=headers,
    )
    assert inst.status_code == 201
    assert inst.json()["instalment_number"] == 2

    dash = client.get("/api/v1/reports/dashboard?preset=30d", headers=headers)
    assert dash.status_code == 200
    assert "kpis" in dash.json()
    assert dash.json()["kpis"]["total_customers"] >= 100

    rep_csv = client.get("/api/v1/reports/export/payments/csv", headers=headers)
    assert rep_csv.status_code == 200
