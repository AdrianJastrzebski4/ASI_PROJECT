import json
from contextlib import asynccontextmanager

import pandas as pd
from fastapi import FastAPI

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
    yield


app = FastAPI(lifespan=lifespan)


@app.get("/healthz")
def healthz():
    s = app.state.settings
    return {"status": "ok", "model_version": s.model_version, "persistence": s.persistence_mode}


@app.post("/predict", response_model=PredictResponse)
def predict(request: PredictRequest):
    s = app.state.settings
    model = app.state.model
    features = app.state.metadata["features"]

    df = pd.DataFrame([request.model_dump(by_alias=True)])[features]
    df = normalize_input(df)

    predicted_class = int(model.predict(df)[0])

    all_probabilities = model.predict_proba(df)[0]
    classes = list(model.classes_)
    positive_index = classes.index(1)
    probability = float(all_probabilities[positive_index])

    print(
        json.dumps(
            {
                "event": "prediction",
                "model_version": s.model_version,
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
        "model_version": s.model_version,
    }
