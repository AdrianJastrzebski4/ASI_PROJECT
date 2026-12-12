from typing import Literal

from pydantic import BaseModel, ConfigDict, Field


class PredictRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")

    type: Literal["L", "M", "H"] = Field(alias="Type")
    air_temperature: float = Field(alias="Air temperature [K]")
    process_temperature: float = Field(alias="Process temperature [K]")
    rotational_speed: int = Field(alias="Rotational speed [rpm]")
    torque: float = Field(alias="Torque [Nm]")
    tool_wear: int = Field(alias="Tool wear [min]")


class PredictResponse(BaseModel):
    predicted_class: int
    probability: float
    model_version: str
