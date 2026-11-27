from typing import Literal
from pydantic import BaseModel, ConfigDict, Field


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class RegisterRequest(BaseModel):
    email: str = Field(min_length=3, max_length=255)
    password: str = Field(min_length=8)
    full_name: str = Field(min_length=1, max_length=100)


class LoginRequest(BaseModel):
    email: str
    password: str


class UserOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: str
    full_name: str
    role: str


class TripOut(BaseModel):
    id: int
    origin: str
    destination: str
    operator: str
    departure_at: str
    bus_type: str
    fare_inr: int
    seats_left: int


class TripPageOut(BaseModel):
    items: list[TripOut]
    total: int
    page: int
    limit: int


class BookingCreateRequest(BaseModel):
    trip_id: int
    seats: int = Field(ge=1, le=6)


class BookingOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    trip_id: int
    passenger_id: int
    seats: int
    amount_inr: int
    status: str
    created_at: str


class BookingPageOut(BaseModel):
    items: list[BookingOut]
    total: int
    page: int
    limit: int


class StatusUpdateRequest(BaseModel):
    status: Literal["boarded", "completed", "held", "confirmed", "cancelled"]


class CancelResponse(BaseModel):
    id: int
    status: str = "cancelled"
    refund_inr: int


class OperatorSummaryOut(BaseModel):
    revenue_inr: int
    bookings_by_status: dict[str, int]
    busiest_route: str
    busiest_route_seats: int


class ReleaseHoldsOut(BaseModel):
    released: int
    booking_ids: list[int]


class TripQueryOut(BaseModel):
    origin: str | None = None
    destination: str | None = None
    max_fare_inr: int | None = None
    bus_type: str | None = None


class TimetableItemOut(BaseModel):
    trip_id: int
    operator: str
    departure_at: str


class AiSearchRequest(BaseModel):
    query: str


class AiSearchResponse(BaseModel):
    parsed: TripQueryOut
    total: int
    trips: list[TripOut]


class AdvisorySearchItemOut(BaseModel):
    id: int
    title: str
    score: float