from datetime import timedelta

import pytest
from fastapi import Depends, FastAPI
from fastapi.testclient import TestClient
from jose import JWTError, jwt
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker
from sqlalchemy.pool import StaticPool

from app import db, models
from app.routers import auth


@pytest.fixture
def client():
    engine = create_engine("sqlite://", connect_args={"check_same_thread": False}, poolclass=StaticPool)
    db.Base.metadata.create_all(bind=engine)
    Session = sessionmaker(bind=engine, autoflush=False)

    def override_get_db():
        session = Session()
        try:
            yield session
        finally:
            session.close()

    app = FastAPI()
    app.include_router(auth.router, prefix="/api/auth")
    app.dependency_overrides[auth.get_db] = override_get_db

    @app.get("/whoami")
    async def whoami(user: models.User = Depends(auth.get_current_user)):
        return {"username": user.username}

    return TestClient(app)


def signup(client, username="asha", password="correct horse battery"):
    return client.post("/api/auth/signup", json={"username": username, "password": password})


def test_password_hash_is_not_plaintext_and_verifies():
    hashed = auth.get_password_hash("s3cret-pass")
    assert hashed != "s3cret-pass"
    assert auth.verify_password("s3cret-pass", hashed)
    assert not auth.verify_password("wrong", hashed)


def test_signing_key_comes_from_settings_not_a_hardcoded_default():
    assert auth.SECRET_KEY == "unit-test-secret-not-for-production"
    assert auth.SECRET_KEY != "cyber_sop_secret_key_change_in_prod"


def test_token_round_trip_and_expiry():
    token = auth.create_access_token({"sub": "asha"}, timedelta(minutes=5))
    assert jwt.decode(token, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])["sub"] == "asha"

    expired = auth.create_access_token({"sub": "asha"}, timedelta(minutes=-1))
    with pytest.raises(JWTError):
        jwt.decode(expired, auth.SECRET_KEY, algorithms=[auth.ALGORITHM])


def test_signup_returns_a_working_token(client):
    response = signup(client)
    assert response.status_code == 200
    body = response.json()
    assert body["username"] == "asha"
    me = client.get("/whoami", headers={"Authorization": f"Bearer {body['access_token']}"})
    assert me.json() == {"username": "asha"}


def test_duplicate_username_is_rejected(client):
    signup(client)
    assert signup(client).status_code == 400


def test_login_succeeds_with_right_password_and_fails_with_wrong_one(client):
    signup(client)
    ok = client.post("/api/auth/login", json={"username": "asha", "password": "correct horse battery"})
    assert ok.status_code == 200 and ok.json()["token_type"] == "bearer"

    bad = client.post("/api/auth/login", json={"username": "asha", "password": "nope"})
    assert bad.status_code == 401

    unknown = client.post("/api/auth/login", json={"username": "ghost", "password": "x"})
    assert unknown.status_code == 401


def test_protected_route_requires_a_valid_token(client):
    assert client.get("/whoami").status_code == 401
    assert client.get("/whoami", headers={"Authorization": "Bearer garbage"}).status_code == 401


def test_token_signed_with_another_key_is_rejected(client):
    signup(client)
    forged = jwt.encode({"sub": "asha"}, "some-other-key", algorithm=auth.ALGORITHM)
    assert client.get("/whoami", headers={"Authorization": f"Bearer {forged}"}).status_code == 401


def test_token_for_a_deleted_user_is_rejected(client):
    token = auth.create_access_token({"sub": "nobody"}, timedelta(minutes=5))
    assert client.get("/whoami", headers={"Authorization": f"Bearer {token}"}).status_code == 401
