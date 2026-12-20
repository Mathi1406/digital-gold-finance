import os
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

os.environ["DATABASE_URL"] = "sqlite:///./test_crm.db"
os.environ["ENVIRONMENT"] = "development"

from app.core.database import Base, get_db
from app.main import app
from app.seed.run_seed import seed_database

TEST_DB_URL = "sqlite:///./test_crm.db"
test_engine = create_engine(TEST_DB_URL, connect_args={"check_same_thread": False})
TestingSessionLocal = sessionmaker(autocommit=False, autoflush=False, bind=test_engine)


def override_get_db():
    db = TestingSessionLocal()
    try:
        yield db
    finally:
        db.close()


app.dependency_overrides[get_db] = override_get_db


@pytest.fixture(scope="session", autouse=True)
def setup_test_db():
    if os.path.exists("test_crm.db"):
        os.remove("test_crm.db")
    Base.metadata.create_all(bind=test_engine)
    db = TestingSessionLocal()
    try:
        seed_database(db)
    finally:
        db.close()
    yield
    test_engine.dispose()
    try:
        if os.path.exists("test_crm.db"):
            os.remove("test_crm.db")
    except PermissionError:
        pass


@pytest.fixture()
def client():
    return TestClient(app)


def login_as(client: TestClient, email: str, password: str = "Demo@1234") -> dict[str, str]:
    resp = client.post("/api/v1/auth/login", json={"email": email, "password": password})
    assert resp.status_code == 200, resp.text
    token = resp.json()["access_token"]
    return {"Authorization": f"Bearer {token}"}
