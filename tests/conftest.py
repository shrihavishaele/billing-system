import os
import warnings

import pytest
from fastapi.testclient import TestClient


# Ensure settings are loaded in a test-friendly way before importing app modules
os.environ.setdefault("ENV", "test")
os.environ.setdefault("DAILY_SALES_REPORT_ENABLED", "false")
os.environ.setdefault("LOG_LEVEL", "INFO")


def pytest_configure(config):
    # python-jose currently triggers a DeprecationWarning internally by using
    # datetime.utcnow(). This is outside our code, so we silence it for tests.
    warnings.filterwarnings(
        "ignore",
        category=DeprecationWarning,
        module=r"jose\.jwt",
        message=r"datetime\.datetime\.utcnow\(\) is deprecated.*",
    )


@pytest.fixture(scope="session")
def app():
    from app.main import app as fastapi_app

    return fastapi_app


@pytest.fixture()
def client(app):
    with TestClient(app) as c:
        yield c


@pytest.fixture()
def db_session():
    from app.db.session import SessionLocal

    with SessionLocal() as db:
        yield db
