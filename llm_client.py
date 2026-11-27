import os
from dotenv import load_dotenv
from pydantic import BaseModel

from mock_llm import mock_parse_trip_request

load_dotenv()


class TripQuery(BaseModel):
    origin: str | None = None
    destination: str | None = None
    max_fare_inr: int | None = None
    bus_type: str | None = None


def extract_trip_query(text: str) -> TripQuery:
    mode = os.getenv("LLM_MODE", "mock").strip().lower()
    if mode != "mock":
        raise ValueError(f"Unsupported LLM_MODE: {mode}")

    raw = mock_parse_trip_request(text)
    if not raw or not raw.strip():
        raise ValueError("Model returned an empty response")

    return TripQuery.model_validate_json(raw)