from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session

from asi_project.api.database import Prediction


class PredictionRepository:
    def __init__(self, engine: Engine | None = None):
        self.engine = engine

    def save(
        self,
        input_data: dict,
        predicted_class: int,
        probability: float,
        model_version: str,
    ) -> None:
        if self.engine is None:
            return

        prediction = Prediction(
            input_data=input_data,
            predicted_class=predicted_class,
            probability=probability,
            model_version=model_version,
        )

        with Session(self.engine) as session:
            session.add(prediction)
            session.commit()
