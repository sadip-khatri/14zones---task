from datetime import timedelta

import jwt

from app.core.config import settings
from app.core.security import create_access_token, hash_password, verify_password
from tests.conftest import auth_header, make_user

REGISTER = {"email": "New@Example.com", "full_name": "New User", "password": "Secret123"}


def test_password_hashing_roundtrip():
    hashed = hash_password("Secret123")
    assert hashed != "Secret123"
    assert verify_password("Secret123", hashed)
    assert not verify_password("wrong", hashed)


def test_register_creates_customer_and_normalises_email(client):
    r = client.post("/api/v1/auth/register", json=REGISTER)
    assert r.status_code == 201
    body = r.json()
    assert body["email"] == "new@example.com"
    assert body["role"] == "CUSTOMER"
    assert "password" not in body and "hashed_password" not in body


def test_register_cannot_choose_admin_role(client):
    r = client.post("/api/v1/auth/register", json={**REGISTER, "role": "ADMIN"})
    assert r.status_code == 201
    assert r.json()["role"] == "CUSTOMER"


def test_register_duplicate_email_conflict(client):
    client.post("/api/v1/auth/register", json=REGISTER)
    r = client.post("/api/v1/auth/register", json={**REGISTER, "email": "new@example.com"})
    assert r.status_code == 409
    assert r.json()["error"]["code"] == "email_taken"


def test_register_validation_errors(client):
    r = client.post("/api/v1/auth/register", json={"email": "nope", "full_name": "x", "password": "short"})
    assert r.status_code == 422
    body = r.json()["error"]
    assert body["code"] == "validation_error"
    assert {d["field"] for d in body["details"]} == {"email", "full_name", "password"}


def test_register_password_needs_letter_and_digit(client):
    r = client.post("/api/v1/auth/register", json={**REGISTER, "password": "onlyletters"})
    assert r.status_code == 422


def test_login_success_and_me(client, customer):
    r = client.post("/api/v1/auth/login", json={"email": "ALICE@test.com", "password": "Passw0rd!"})
    assert r.status_code == 200
    data = r.json()
    assert data["token_type"] == "bearer" and data["expires_in"] == settings.ACCESS_TOKEN_EXPIRE_MINUTES * 60
    me = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {data['access_token']}"})
    assert me.status_code == 200 and me.json()["email"] == "alice@test.com"


def test_oauth2_form_login_for_swagger(client, customer):
    r = client.post("/api/v1/auth/token", data={"username": "alice@test.com", "password": "Passw0rd!"})
    assert r.status_code == 200 and r.json()["access_token"]


def test_login_wrong_password_and_unknown_email_are_indistinguishable(client, customer):
    a = client.post("/api/v1/auth/login", json={"email": "alice@test.com", "password": "bad"})
    b = client.post("/api/v1/auth/login", json={"email": "ghost@test.com", "password": "bad"})
    assert a.status_code == b.status_code == 401
    assert a.json() == b.json()


def test_deactivated_user_cannot_login_or_use_old_token(client, db):
    user = make_user(db, "off@test.com", active=True)
    headers = auth_header(user)
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 200
    user.is_active = False
    db.commit()
    assert client.get("/api/v1/auth/me", headers=headers).status_code == 401
    r = client.post("/api/v1/auth/login", json={"email": "off@test.com", "password": "Passw0rd!"})
    assert r.status_code == 403 and r.json()["error"]["code"] == "account_disabled"


def test_protected_endpoint_requires_token(client):
    r = client.get("/api/v1/auth/me")
    assert r.status_code == 401
    assert r.headers["www-authenticate"] == "Bearer"
    assert r.json()["error"]["code"] == "not_authenticated"


def test_expired_token_rejected(client, customer):
    token, _ = create_access_token(customer.id, customer.role, expires_delta=timedelta(seconds=-5))
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "token_expired"


def test_tampered_or_wrong_key_token_rejected(client, customer):
    forged = jwt.encode({"sub": str(customer.id), "type": "access", "iat": 1, "exp": 9999999999}, "wrong-key", "HS256")
    r = client.get("/api/v1/auth/me", headers={"Authorization": f"Bearer {forged}"})
    assert r.status_code == 401 and r.json()["error"]["code"] == "invalid_token"
    assert client.get("/api/v1/auth/me", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_role_claim_in_token_is_not_trusted(client, customer):
    """A customer cannot escalate by minting a token that claims ADMIN."""
    token, _ = create_access_token(customer.id, "ADMIN")
    r = client.get("/api/v1/users", headers={"Authorization": f"Bearer {token}"})
    assert r.status_code == 403
