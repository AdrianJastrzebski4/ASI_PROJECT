import pandas as pd
import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, select
from sqlalchemy.orm import Session

from asi_project.api import app as api
from asi_project.api.database import Prediction

AUTH_HEADERS = {"X-API-Key": "test-key"}
GOOD_REQUEST = {
    "Type": "M",
    "Air temperature [K]": 298.9,
    "Process temperature [K]": 309.2,
    "Rotational speed [rpm]": 1412,
    "Torque [Nm]": 44.1,
    "Tool wear [min]": 140,
}


class FakeSklearnModel:
    classes_ = [0, 1]

    def predict(self, df):
        return [1]

    def predict_proba(self, df):
        return [[0.2, 0.8]]


class FakeAutoGluonModel:
    def predict(self, df):
        return pd.Series([1])

    def predict_proba(self, df):
        return pd.DataFrame({1: [0.8], 0: [0.2]})


@pytest.fixture(params=[FakeSklearnModel, FakeAutoGluonModel], ids=["sklearn", "autogluon"])
def load_calls(request, monkeypatch):
    calls = []
    model_cls = request.param

    def fake_load(path):
        calls.append(path)
        return model_cls(), {"features": list(GOOD_REQUEST), "model_version": "test-version"}

    monkeypatch.setenv("API_KEY", "test-key")
    monkeypatch.setenv("PERSISTENCE_MODE", "disabled")
    monkeypatch.setattr(api, "load_model_package", fake_load)
    return calls


@pytest.fixture
def client(load_calls):
    with TestClient(api.app) as c:
        yield c


def test_healthz(client):
    response = client.get("/healthz")
    assert response.status_code == 200
    assert response.json() == {
        "status": "ok",
        "model_version": "test-version",
        "persistence": "disabled",
    }


def test_predict_ok(client):
    response = client.post("/predict", json=GOOD_REQUEST, headers=AUTH_HEADERS)
    assert response.status_code == 200
    assert response.json() == {
        "predicted_class": 1,
        "probability": 0.8,
        "model_version": "test-version",
    }


def test_predict_wrong_type_returns_422(client):
    response = client.post(
        "/predict",
        json={**GOOD_REQUEST, "Torque [Nm]": "abc"},
        headers=AUTH_HEADERS,
    )
    assert response.status_code == 422


def test_predict_unknown_type_returns_422(client):
    response = client.post(
        "/predict",
        json={**GOOD_REQUEST, "Type": "Z"},
        headers=AUTH_HEADERS,
    )
    assert response.status_code == 422


def test_model_loaded_once(client, load_calls):
    for _ in range(3):
        response = client.post("/predict", json=GOOD_REQUEST, headers=AUTH_HEADERS)
        assert response.status_code == 200
    assert len(load_calls) == 1


def test_predict_missing_api_key_returns_401(client):
    response = client.post("/predict", json=GOOD_REQUEST)
    assert response.status_code == 401


def test_predict_invalid_api_key_returns_401(client):
    response = client.post(
        "/predict",
        json=GOOD_REQUEST,
        headers={"X-API-Key": "wrong-key"},
    )
    assert response.status_code == 401


def test_predict_saved_to_sql(load_calls, monkeypatch, tmp_path):
    db_path = tmp_path / "predictions.db"
    database_url = f"sqlite:///{db_path.as_posix()}"

    monkeypatch.setenv("PERSISTENCE_MODE", "sql")
    monkeypatch.setenv("DATABASE_URL", database_url)

    with TestClient(api.app) as client:
        response = client.post(
            "/predict",
            json=GOOD_REQUEST,
            headers=AUTH_HEADERS,
        )
        assert response.status_code == 200

    engine = create_engine(database_url)

    try:
        with Session(engine) as session:
            prediction = session.scalars(select(Prediction)).one()

            assert prediction.created_at is not None
            assert prediction.input_data == GOOD_REQUEST
            assert prediction.predicted_class == 1
            assert prediction.probability == 0.8
            assert prediction.model_version == "test-version"
    finally:
        engine.dispose()


def test_predict_disabled_no_database(load_calls, monkeypatch, tmp_path):
    db_path = tmp_path / "predictions.db"
    database_url = f"sqlite:///{db_path.as_posix()}"

    monkeypatch.setenv("PERSISTENCE_MODE", "disabled")
    monkeypatch.setenv("DATABASE_URL", database_url)

    with TestClient(api.app) as client:
        response = client.post(
            "/predict",
            json=GOOD_REQUEST,
            headers=AUTH_HEADERS,
        )

        assert response.status_code == 200
        assert response.json() == {
            "predicted_class": 1,
            "probability": 0.8,
            "model_version": "test-version",
        }

    assert not db_path.exists()
