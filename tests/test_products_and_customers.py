from __future__ import annotations

from datetime import date, timedelta
from uuid import uuid4

from app.core.jwt import create_access_token
from app.core.security import hash_password
from app.db.models.batch import Batch
from app.db.models.customer import Customer
from app.db.models.product import Product
from app.db.models.user import User


def _make_auth_header_for_user(user: User) -> dict[str, str]:
    token = create_access_token(sub=str(user.id), role=(user.role or ""))
    return {"Authorization": f"Bearer {token}"}


def _create_staff_user(db) -> User:
    email = f"staff_{uuid4().hex}@test.local"
    user = User(
        email=email,
        hashed_password=hash_password("test-password"),
        role="staff",
        is_active=True,
        is_deleted=False,
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    return user


def test_products_requires_auth(client):
    res = client.get("/api/v1/products")
    assert res.status_code == 401
    body = res.json()
    assert body["error"] == "UNAUTHORIZED"


def test_list_products_and_batches(client, db_session):
    user = _create_staff_user(db_session)
    headers = _make_auth_header_for_user(user)

    sku = f"SKU-{uuid4().hex[:12]}"
    product = Product(name="Test Product", sku=sku, is_active=True, is_deleted=False)
    db_session.add(product)
    db_session.commit()
    db_session.refresh(product)

    batch = Batch(
        product_id=product.id,
        batch_number=f"B-{uuid4().hex[:8]}",
        expiry_date=(date.today() + timedelta(days=30)),
        quantity=10,
        is_active=True,
        is_deleted=False,
    )
    db_session.add(batch)
    db_session.commit()
    db_session.refresh(batch)

    res = client.get("/api/v1/products", headers=headers)
    assert res.status_code == 200
    products = res.json()
    assert any(p.get("sku") == sku for p in products)

    res2 = client.get(f"/api/v1/products/{product.id}/batches", headers=headers)
    assert res2.status_code == 200
    batches = res2.json()
    assert any(b.get("id") == batch.id for b in batches)

    res3 = client.get("/api/v1/products/0/batches", headers=headers)
    assert res3.status_code == 422
    err = res3.json()
    assert err["error"] == "VALIDATION_ERROR"


def test_create_customer_name_only(client, db_session):
    user = _create_staff_user(db_session)
    headers = _make_auth_header_for_user(user)

    res = client.post("/api/v1/customers", headers=headers, json={"name": "Alice"})
    if res.status_code != 201:
        print("status", res.status_code)
        print("body", res.text)
    assert res.status_code == 201
    body = res.json()
    assert body["name"] == "Alice"
    assert body.get("phone") is None

    # cleanup (best-effort)
    customer_id = body.get("id")
    if isinstance(customer_id, int):
        customer = db_session.get(Customer, customer_id)
        if customer is not None:
            db_session.delete(customer)
            db_session.commit()
