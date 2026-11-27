import math
from advisories import ADVISORIES
from algo import merge_sorted
from llm_client import extract_trip_query
from mock_llm import mock_embed
from datetime import datetime
import logging
from pathlib import Path
import time

from fastapi import BackgroundTasks, Depends, FastAPI, HTTPException, Query, Request, status
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy.orm import Session, joinedload

from db import Base, engine, get_db
import models
import schemas
from seed_data import DESK_NOW, FMT
from security import (
    create_access_token,
    get_current_user,
    hash_password,
    require_roles,
    verify_password,
)

Base.metadata.create_all(bind=engine)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger("seatdesk")

ACTIVE_SEAT_STATUSES = ("held", "confirmed", "boarded", "completed")
NOTIFICATIONS_PATH = Path("notifications.log")

app = FastAPI(title="SeatDesk API")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["http://localhost:5500"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.middleware("http")
async def process_time_middleware(request: Request, call_next):
    start = time.perf_counter()
    response = await call_next(request)
    elapsed = time.perf_counter() - start
    response.headers["X-Process-Time"] = f"{elapsed:.6f}"
    logger.info("%s %s -> %s (%.6fs)", request.method, request.url.path, response.status_code, elapsed)
    return response


def hours_until(departure_at: str, now: str) -> float:
    return (
        datetime.strptime(departure_at, FMT) - datetime.strptime(now, FMT)
    ).total_seconds() / 3600


def minutes_elapsed(created_at: str, now: str) -> float:
    return (
        datetime.strptime(now, FMT) - datetime.strptime(created_at, FMT)
    ).total_seconds() / 60


def compute_seats_left(db: Session, trip: models.Trip) -> int:
    bookings = db.query(models.Booking).filter(models.Booking.trip_id == trip.id).all()
    held_or_used = sum(b.seats for b in bookings if b.status in ACTIVE_SEAT_STATUSES)
    return trip.total_seats - held_or_used


def serialize_trip(db: Session, trip: models.Trip) -> schemas.TripOut:
    route = trip.route or db.query(models.Route).filter(models.Route.id == trip.route_id).first()
    return schemas.TripOut(
        id=trip.id,
        origin=route.origin if route else "",
        destination=route.destination if route else "",
        operator=trip.operator,
        departure_at=trip.departure_at,
        bus_type=trip.bus_type,
        fare_inr=trip.fare_inr,
        seats_left=compute_seats_left(db, trip),
    )


def append_booking_notification(booking_id: int, message: str) -> None:
    with NOTIFICATIONS_PATH.open("a", encoding="utf-8") as f:
        f.write(f"booking {booking_id}: {message}\n")


@app.get("/health")
def health():
    return {"status": "ok"}


@app.post("/auth/register", response_model=schemas.TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: schemas.RegisterRequest, db: Session = Depends(get_db)):
    if len(payload.password.encode("utf-8")) > 72:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at most 72 bytes",
        )
    existing = db.query(models.User).filter(models.User.email == payload.email).first()
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Email already registered",
        )
    user = models.User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        full_name=payload.full_name,
        role="passenger",
    )
    db.add(user)
    db.commit()
    db.refresh(user)
    token = create_access_token(user.id, user.role)
    return schemas.TokenResponse(access_token=token, token_type="bearer")


@app.post("/auth/login", response_model=schemas.TokenResponse)
def login(payload: schemas.LoginRequest, db: Session = Depends(get_db)):
    user = db.query(models.User).filter(models.User.email == payload.email).first()
    if user is None or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="wrong email or password",
        )
    token = create_access_token(user.id, user.role)
    return schemas.TokenResponse(access_token=token, token_type="bearer")


@app.get("/auth/me", response_model=schemas.UserOut)
def auth_me(current_user: models.User = Depends(get_current_user)):
    return current_user


@app.get("/trips", response_model=schemas.TripPageOut)
def list_trips(
    origin: str | None = None,
    destination: str | None = None,
    bus_type: str | None = None,
    max_fare: int | None = Query(default=None, gt=0),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    db: Session = Depends(get_db),
):
    query = (
        db.query(models.Trip)
        .join(models.Route, models.Trip.route_id == models.Route.id)
        .options(joinedload(models.Trip.route))
        .filter(models.Trip.departure_at >= DESK_NOW)
        .order_by(models.Trip.id.asc())
    )

    if origin is not None and origin != "":
        query = query.filter(models.Route.origin.ilike(origin))
    if destination is not None and destination != "":
        query = query.filter(models.Route.destination.ilike(destination))
    if bus_type is not None and bus_type != "":
        query = query.filter(models.Trip.bus_type.ilike(bus_type))
    if max_fare is not None:
        query = query.filter(models.Trip.fare_inr <= max_fare)

    all_trips = query.all()
    total = len(all_trips)
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit
    page_items = [serialize_trip(db, t) for t in all_trips[start_idx:end_idx]]

    return schemas.TripPageOut(
        items=page_items,
        total=total,
        page=page,
        limit=limit,
    )


@app.get("/trips/{trip_id}", response_model=schemas.TripOut)
def get_trip(trip_id: int, db: Session = Depends(get_db)):
    trip = (
        db.query(models.Trip)
        .options(joinedload(models.Trip.route))
        .filter(models.Trip.id == trip_id)
        .first()
    )
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")
    return serialize_trip(db, trip)


@app.post("/bookings", response_model=schemas.BookingOut, status_code=status.HTTP_201_CREATED)
def create_booking(
    payload: schemas.BookingCreateRequest,
    background_tasks: BackgroundTasks,
    current_user: models.User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    trip = db.query(models.Trip).filter(models.Trip.id == payload.trip_id).first()
    if trip is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Trip not found")

    if trip.departure_at < DESK_NOW:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Trip has already departed",
        )

    seats_left = compute_seats_left(db, trip)
    if payload.seats > seats_left:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Only {seats_left} seats are left on this trip",
        )

    booking = models.Booking(
        trip_id=trip.id,
        passenger_id=current_user.id,
        seats=payload.seats,
        amount_inr=payload.seats * trip.fare_inr,
        status="held",
        created_at=DESK_NOW,
    )
    db.add(booking)
    db.commit()
    db.refresh(booking)

    background_tasks.add_task(
        append_booking_notification,
        booking.id,
        f"held {booking.seats} seat(s) for trip {booking.trip_id} (INR {booking.amount_inr})",
    )
    return booking


@app.get("/bookings", response_model=schemas.BookingPageOut)
def list_bookings(
    status_filter: str | None = Query(default=None, alias="status"),
    page: int = Query(default=1, ge=1),
    limit: int = Query(default=10, ge=1, le=50),
    current_user: models.User = Depends(require_roles("passenger", "operator")),
    db: Session = Depends(get_db),
):
    query = db.query(models.Booking).order_by(models.Booking.id.asc())
    if current_user.role == "passenger":
        query = query.filter(models.Booking.passenger_id == current_user.id)
    if status_filter is not None and status_filter != "":
        query = query.filter(models.Booking.status == status_filter)

    all_bookings = query.all()
    total = len(all_bookings)
    start_idx = (page - 1) * limit
    end_idx = start_idx + limit

    return schemas.BookingPageOut(
        items=all_bookings[start_idx:end_idx],
        total=total,
        page=page,
        limit=limit,
    )


@app.post("/bookings/{booking_id}/pay", response_model=schemas.BookingOut)
def pay_booking(
    booking_id: int,
    current_user: models.User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = db.query(models.Booking).filter(models.Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    if booking.passenger_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your booking")
    if booking.status != "held":
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only held bookings can be paid",
        )

    booking.status = "confirmed"
    ledger_entry = models.Ledger(
        booking_id=booking.id,
        entry_type="charge",
        amount_inr=booking.amount_inr,
    )
    db.add(ledger_entry)
    db.commit()
    db.refresh(booking)
    return booking


@app.patch("/bookings/{booking_id}/status", response_model=schemas.BookingOut)
def update_booking_status(
    booking_id: int,
    payload: schemas.StatusUpdateRequest,
    current_user: models.User = Depends(require_roles("operator", "conductor")),
    db: Session = Depends(get_db),
):
    booking = db.query(models.Booking).filter(models.Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")

    if payload.status not in ("boarded", "completed"):
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Status update only allows boarded or completed",
        )

    valid_move = (
        (booking.status == "confirmed" and payload.status == "boarded")
        or (booking.status == "boarded" and payload.status == "completed")
    )
    if not valid_move:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid status transition from {booking.status} to {payload.status}",
        )

    booking.status = payload.status
    db.commit()
    db.refresh(booking)
    return booking


@app.post("/bookings/{booking_id}/cancel", response_model=schemas.CancelResponse)
def cancel_booking(
    booking_id: int,
    current_user: models.User = Depends(require_roles("passenger")),
    db: Session = Depends(get_db),
):
    booking = db.query(models.Booking).filter(models.Booking.id == booking_id).first()
    if booking is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Booking not found")
    if booking.passenger_id != current_user.id:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Not your booking")
    if booking.status not in ("held", "confirmed"):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Booking cannot be cancelled in its current status",
        )

    refund_inr = 0
    if booking.status == "confirmed":
        trip = db.query(models.Trip).filter(models.Trip.id == booking.trip_id).first()
        hrs = hours_until(trip.departure_at, DESK_NOW) if trip else 0.0
        if hrs >= 24.0:
            pct = 90
        elif hrs >= 12.0:
            pct = 50
        else:
            pct = 0
        refund_inr = (booking.amount_inr * pct) // 100
        if refund_inr > 0:
            db.add(
                models.Ledger(
                    booking_id=booking.id,
                    entry_type="refund",
                    amount_inr=refund_inr,
                )
            )

    booking.status = "cancelled"
    db.commit()
    return schemas.CancelResponse(
        id=booking.id,
        status="cancelled",
        refund_inr=refund_inr,
    )


@app.get("/operator/summary", response_model=schemas.OperatorSummaryOut)
def operator_summary(
    current_user: models.User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    ledger_rows = db.query(models.Ledger).all()
    charges = sum(r.amount_inr for r in ledger_rows if r.entry_type == "charge")
    refunds = sum(r.amount_inr for r in ledger_rows if r.entry_type == "refund")
    revenue_inr = charges - refunds

    all_bookings = db.query(models.Booking).all()
    bookings_by_status: dict[str, int] = {}
    for b in all_bookings:
        bookings_by_status[b.status] = bookings_by_status.get(b.status, 0) + 1

    routes = db.query(models.Route).order_by(models.Route.id.asc()).all()
    trips = db.query(models.Trip).all()
    trip_route_map = {t.id: t.route_id for t in trips}

    seats_by_route: dict[int, int] = {r.id: 0 for r in routes}
    for b in all_bookings:
        if b.status != "cancelled":
            rid = trip_route_map.get(b.trip_id)
            if rid is not None:
                seats_by_route[rid] = seats_by_route.get(rid, 0) + b.seats

    best_route = routes[0] if routes else None
    best_seats = -1
    for r in routes:
        r_seats = seats_by_route.get(r.id, 0)
        if r_seats > best_seats:
            best_seats = r_seats
            best_route = r

    busiest_route = (
        f"{best_route.origin} to {best_route.destination}" if best_route else ""
    )
    busiest_route_seats = max(best_seats, 0)

    return schemas.OperatorSummaryOut(
        revenue_inr=revenue_inr,
        bookings_by_status=bookings_by_status,
        busiest_route=busiest_route,
        busiest_route_seats=busiest_route_seats,
    )


@app.post("/operator/release-stale-holds", response_model=schemas.ReleaseHoldsOut)
def release_stale_holds(
    current_user: models.User = Depends(require_roles("operator")),
    db: Session = Depends(get_db),
):
    held_bookings = (
        db.query(models.Booking)
        .filter(models.Booking.status == "held")
        .order_by(models.Booking.id.asc())
        .all()
    )
    released_ids: list[int] = []
    for b in held_bookings:
        if minutes_elapsed(b.created_at, DESK_NOW) > 15.0:
            b.status = "cancelled"
            released_ids.append(b.id)

    if released_ids:
        db.commit()

    return schemas.ReleaseHoldsOut(
        released=len(released_ids),
        booking_ids=released_ids,
    )

def cosine_similarity(a: list[float], b: list[float]) -> float:
    dot = sum(x * y for x, y in zip(a, b))
    mag_a = math.sqrt(sum(x * x for x in a))
    mag_b = math.sqrt(sum(y * y for y in b))
    if mag_a == 0.0 or mag_b == 0.0:
        return 0.0
    return dot / (mag_a * mag_b)


@app.get("/routes/{route_id}/timetable", response_model=list[schemas.TimetableItemOut])
def route_timetable(
    route_id: int,
    operator_a: str = Query(...),
    operator_b: str = Query(...),
    db: Session = Depends(get_db),
):
    route = db.query(models.Route).filter(models.Route.id == route_id).first()
    if route is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Route not found")

    trips = (
        db.query(models.Trip)
        .filter(
            models.Trip.route_id == route_id,
            models.Trip.departure_at >= DESK_NOW,
        )
        .all()
    )

    list_a = sorted(
        [t for t in trips if t.operator.lower() == operator_a.strip().lower()],
        key=lambda t: t.departure_at,
    )
    list_b = sorted(
        [t for t in trips if t.operator.lower() == operator_b.strip().lower()],
        key=lambda t: t.departure_at,
    )

    merged = merge_sorted(list_a, list_b, key=lambda t: t.departure_at)
    return [
        schemas.TimetableItemOut(
            trip_id=t.id,
            operator=t.operator,
            departure_at=t.departure_at,
        )
        for t in merged
    ]


@app.post("/ai/search", response_model=schemas.AiSearchResponse)
def ai_search(
    payload: schemas.AiSearchRequest,
    db: Session = Depends(get_db),
):
    try:
        parsed = extract_trip_query(payload.query)
    except Exception as exc:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail=f"Could not parse trip request: {exc}",
        )

    query = (
        db.query(models.Trip)
        .join(models.Route, models.Trip.route_id == models.Route.id)
        .options(joinedload(models.Trip.route))
        .filter(models.Trip.departure_at >= DESK_NOW)
        .order_by(models.Trip.id.asc())
    )

    if parsed.origin:
        query = query.filter(models.Route.origin.ilike(parsed.origin))
    if parsed.destination:
        query = query.filter(models.Route.destination.ilike(parsed.destination))
    if parsed.bus_type:
        query = query.filter(models.Trip.bus_type.ilike(parsed.bus_type))
    if parsed.max_fare_inr is not None:
        query = query.filter(models.Trip.fare_inr <= parsed.max_fare_inr)

    matches = query.all()
    total = len(matches)
    top_trips = [serialize_trip(db, t) for t in matches[:5]]

    return schemas.AiSearchResponse(
        parsed=schemas.TripQueryOut(
            origin=parsed.origin,
            destination=parsed.destination,
            max_fare_inr=parsed.max_fare_inr,
            bus_type=parsed.bus_type,
        ),
        total=total,
        trips=top_trips,
    )


@app.get("/advisories/search", response_model=list[schemas.AdvisorySearchItemOut])
def search_advisories(
    q: str = Query(..., min_length=3),
    top_k: int = Query(default=3, ge=1, le=8),
):
    q_vec = mock_embed(q)
    scored = []
    for adv in ADVISORIES:
        doc_text = f"{adv['title']} {adv['text']}"
        d_vec = mock_embed(doc_text)
        sim = cosine_similarity(q_vec, d_vec)
        scored.append((-round(sim, 4), adv["id"], adv["title"], round(sim, 4)))

    scored.sort(key=lambda item: (item[0], item[1]))
    return [
        schemas.AdvisorySearchItemOut(
            id=item[1],
            title=item[2],
            score=item[3],
        )
        for item in scored[:top_k]
    ]