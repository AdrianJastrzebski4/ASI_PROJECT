import json
from contextlib import asynccontextmanager

import numpy as np
import pandas as pd
from fastapi import Depends, FastAPI

from asi_project.api.auth import verify_api_key
from asi_project.api.database import init_database
from asi_project.api.repository import PredictionRepository
from asi_project.api.schema import PredictRequest, PredictResponse
from asi_project.api.settings import get_settings
from asi_project.data import normalize_input
from asi_project.model_package import load_model_package


@asynccontextmanager
async def lifespan(app):
    s = get_settings()
    app.state.settings = s
    app.state.model, app.state.metadata = load_model_package(s.model_path)
    print("Model wczytany:", s.model_path)

    engine = None
    if s.persistence_mode == "sql":
        engine = init_database(s.database_url)

    app.state.repository = PredictionRepository(engine)

    try:
        yield
    finally:
        if engine is not None:
            engine.dispose()


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
def healthz():
    s = app.state.settings
    return {
        "status": "ok",
        "model_version": app.state.metadata["model_version"],
        "persistence": s.persistence_mode,
    }


def get_prediction(model, df):
    proba = model.predict_proba(df)

    if not isinstance(proba, pd.DataFrame):
        proba = pd.DataFrame(proba, columns=list(model.classes_))

    probability = float(proba.iloc[0].loc[1])
    predicted_class = int(np.asarray(model.predict(df))[0])
    return predicted_class, probability


@app.post(
    "/predict",
    response_model=PredictResponse,
    dependencies=[Depends(verify_api_key)],
)
def predict(request: PredictRequest):
    s = app.state.settings
    model = app.state.model
    features = app.state.metadata["features"]
    model_version = app.state.metadata["model_version"]

    df = pd.DataFrame([request.model_dump(by_alias=True)])[features]
    df = normalize_input(df)

    predicted_class, probability = get_prediction(model, df)

    app.state.repository.save(
        input_data=request.model_dump(by_alias=True),
        predicted_class=predicted_class,
        probability=probability,
        model_version=model_version,
    )

    print(
        json.dumps(
            {
                "event": "prediction",
                "model_version": model_version,
                "predicted_class": predicted_class,
                "probability": probability,
                "persistence": s.persistence_mode,
            }
        ),
        flush=True,
    )

    return {
        "predicted_class": predicted_class,
        "probability": probability,
        "model_version": model_version,
    }
