import bcrypt

from db import Base, SessionLocal, engine
import models
import seed_data


def _hash_password(plain_password: str) -> str:
    return bcrypt.hashpw(plain_password.encode("utf-8"), bcrypt.gensalt()).decode("utf-8")


def load() -> None:
    Base.metadata.drop_all(bind=engine)
    Base.metadata.create_all(bind=engine)

    data = seed_data.build()
    password_hash = _hash_password(data["demo_password"])

    db = SessionLocal()
    try:
        users = [
            models.User(
                id=u["id"],
                email=u["email"],
                password_hash=password_hash,
                full_name=u["full_name"],
                role=u["role"],
            )
            for u in data["users"]
        ]
        db.add_all(users)
        db.flush()

        routes = [
            models.Route(
                id=r["id"],
                origin=r["origin"],
                destination=r["destination"],
                distance_km=r["distance_km"],
            )
            for r in data["routes"]
        ]
        db.add_all(routes)
        db.flush()

        trips = [
            models.Trip(
                id=t["id"],
                route_id=t["route_id"],
                operator=t["operator"],
                departure_at=t["departure_at"],
                bus_type=t["bus_type"],
                fare_inr=t["fare_inr"],
                total_seats=t["total_seats"],
            )
            for t in data["trips"]
        ]
        db.add_all(trips)
        db.flush()

        bookings = [
            models.Booking(
                id=b["id"],
                trip_id=b["trip_id"],
                passenger_id=b["passenger_id"],
                seats=b["seats"],
                amount_inr=b["amount_inr"],
                status=b["status"],
                created_at=b["created_at"],
            )
            for b in data["bookings"]
        ]
        db.add_all(bookings)
        db.flush()

        ledger_rows = [
            models.Ledger(
                id=idx + 1,
                booking_id=entry["booking_id"],
                entry_type=entry["entry_type"],
                amount_inr=entry["amount_inr"],
            )
            for idx, entry in enumerate(data["ledger"])
        ]
        db.add_all(ledger_rows)

        db.commit()
        print(
            f"loaded: users={len(users)} routes={len(routes)} "
            f"trips={len(trips)} bookings={len(bookings)} ledger={len(ledger_rows)}"
        )
    except Exception:
        db.rollback()
        raise
    finally:
        db.close()


if __name__ == "__main__":
    load()