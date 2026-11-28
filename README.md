# SeatDesk

Secured seat-booking desk for intercity bus travel: SQLAlchemy database, FastAPI
backend, algorithms toolkit with a mock assistant, and a plain HTML/CSS/JS client.

## Run

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env
python load_seed.py
uvicorn main:app --port 8000
```

In a second terminal, serve the client from the `web/` folder:

```
cd web
python -m http.server 5500
```

Open http://localhost:5500. The API runs on http://127.0.0.1:8000.

## Configuration

| Key | Meaning |
|---|---|
| DATABASE_URL | Database URL. Default: `sqlite:///./seatdesk.db` |
| JWT_SECRET | Secret used to sign tokens (at least 32 characters) |
| JWT_EXPIRE_MINUTES | Token lifetime in minutes |
| LLM_MODE | `mock` (default, offline) or `gemini` (hosted model) |
| GEMINI_API_KEY | Left blank; only needed when LLM_MODE=gemini |

To use a hosted PostgreSQL database, change DATABASE_URL. Rows are inserted with
explicit ids, which does not advance PostgreSQL sequences, so after loading run for
each of the five tables:
`SELECT setval(pg_get_serial_sequence('users','id'), (SELECT MAX(id) FROM users));`

## Endpoint table

| Method and path | Who may call it | Success | Failure cases |
|---|---|---|---|
| GET /health | anyone | 200 | none |
| POST /auth/register | anyone | 201 token | 400 email already registered; 422 bad password or missing field |
| POST /auth/login | anyone | 200 token | 401 Wrong email or password |
| GET /auth/me | signed-in user | 200 | 401 |
| GET /trips | anyone | 200 page of trips | 422 invalid query |
| GET /trips/{trip_id} | anyone | 200 | 404 |
| POST /bookings | passenger | 201 | 401, 403, 422, 404, 400 |
| GET /bookings | passenger (own), operator (all) | 200 page | 401; 403 conductor |
| POST /bookings/{id}/pay | owner passenger | 200 confirmed | 403 not owner; 400 not held; 404 |
| PATCH /bookings/{id}/status | operator, conductor | 200 | 403 other roles; 400 invalid move; 422 bad status; 404 |
| POST /bookings/{id}/cancel | owner passenger | 200 with refund_inr | 403; 400 not cancellable; 404 |
| GET /operator/summary | operator | 200 | 401; 403 |
| POST /operator/release-stale-holds | operator | 200 | 401; 403 |
| GET /routes/{route_id}/timetable | anyone | 200 | 404 unknown route; 422 missing operator_a/operator_b |
| POST /ai/search | anyone | 200 | 422 invalid body; 502 empty or invalid model reply |
| GET /advisories/search | anyone | 200 ranked list | 422 q too short or top_k outside 1 to 8 |

## Algorithms

| Function | Time complexity |
|---|---|
| merge_sorted | O(n + m) |
| second_highest_fare | O(n) |
| duplicate_bookings | O(n) |
| pairs_for_budget_nested | O(n^2); 1225 comparisons for 50 fares (50 x 49 / 2) |
| pairs_for_budget_hashed | O(n); 50 dictionary lookups |

A dictionary lookup takes about the same time whatever the size of the list, because
the key's hash points straight to its slot instead of scanning the entries.

## Verification log

### SQL reports R1 to R5
```
-- query 1: 10 rows
origin | destination | bookings | seats | amount_inr
Bengaluru | Chennai | 6 | 24 | 16440
Chennai | Bengaluru | 9 | 21 | 12230
Bengaluru | Hyderabad | 11 | 27 | 33070
Hyderabad | Bengaluru | 7 | 21 | 27900
Pune | Mumbai | 8 | 21 | 6620
Mumbai | Pune | 10 | 29 | 9730
Mumbai | Goa | 7 | 17 | 15450
Goa | Mumbai | 16 | 38 | 37440
Pune | Goa | 8 | 24 | 22100
Hyderabad | Pune | 10 | 18 | 14220

-- query 2: 2 rows
bus_type | total_amount_inr
AC Seater | 67750
AC Sleeper | 70000

-- query 3: 4 rows
id | origin | destination | bookings
13 | Bengaluru | Hyderabad | 0
17 | Hyderabad | Bengaluru | 0
20 | Hyderabad | Bengaluru | 0
50 | Hyderabad | Pune | 0

-- query 4: 12 rows
id | created_at
8 | 2026-12-01 08:40:00
11 | 2026-12-01 08:02:00
14 | 2026-12-01 08:34:00
25 | 2026-12-01 08:02:00
28 | 2026-12-01 08:07:00
58 | 2026-12-01 08:41:00
63 | 2026-12-01 08:44:00
78 | 2026-12-01 08:29:00
104 | 2026-12-01 08:36:00
105 | 2026-12-01 08:09:00
106 | 2026-12-01 08:20:00
107 | 2026-12-01 08:21:00

-- query 5: 2 rows
entry_type | entries | total_amount_inr
charge | 90 | 195670
refund | 12 | 12965
```
R3 interpretation: an INNER JOIN between trips and bookings returns 46 rows, the trips
with at least one booking. COUNT(*) would report 1 for each of the four empty trips,
because the LEFT JOIN produces one row full of NULLs for them and COUNT(*) counts that row.

### Reference walkthrough W01 to W28
```
W01 GET /health -> 200  OK
    {"status": "ok"}
W02 POST /auth/login body={"email": "aarav@mail.test", "password": "wrong"} -> 401  OK
    {"detail": "Wrong email or password"}
W03 GET /auth/me as aarav -> 200  OK
    {"id": 5, "email": "aarav@mail.test", "full_name": "Aarav Rao", "role": "passenger"}
    password_hash in body: False
W04 GET /auth/me -> 401  OK
    {"detail": "Not authenticated"}
W05 POST /auth/register body={"email": "new.user@mail.test", "password": "Passw0rd!", "full_name": "New User"} -> 201  OK
    {"access_token": "<token>", "token_type": "bearer"}
W06 POST /auth/register body={"email": "new.user@mail.test", "password": "Passw0rd!", "full_name": "New User"} -> 400  OK
    {"detail": "Email already registered"}
W07 POST /auth/register body={"email": "new.user@mail.test", "password": "short", "full_name": "New User"} -> 422  OK
    {"detail": [{"type": "string_too_short", "loc": ["body", "password"], "msg": "String should have at least 8 characters", "input": "short", "ctx": {"min_length": 8}}]}
W08 GET /trips -> 200  OK
    total=40 page=1 limit=10 ids=[2, 3, 4, 5, 7, 8, 9, 10, 12, 13]
    X-Process-Time header: 0.017650
    first item: {"id": 2, "origin": "Bengaluru", "destination": "Chennai", "operator": "Highway Kings", "departure_at": "2026-12-01 18:00:00", "bus_type": "AC Sleeper", "fare_inr": 920, "seats_left": 26}
W09 GET /trips?origin=Pune&destination=Goa -> 200  OK
    total=4 page=1 limit=10 ids=[42, 43, 44, 45]
W10 GET /trips?max_fare=600 -> 200  OK
    total=12 page=1 limit=10 ids=[5, 8, 9, 10, 22, 23, 24, 25, 27, 28]
W11 GET /trips?origin=pune&destination=goa&max_fare=800 -> 200  OK
    total=2 page=1 limit=10 ids=[42, 43]
W12 GET /trips?page=2&limit=15 -> 200  OK
    total=40 page=2 limit=15 ids=[20, 22, 23, 24, 25, 27, 28, 29, 30, 32, 33, 34, 35, 37, 38]
W13 GET /trips?max_fare=0 -> 422  OK
    {"detail": [{"type": "greater_than", "loc": ["query", "max_fare"], "msg": "Input should be greater than 0", "input": "0", "ctx": {"gt": 0}}]}
W13 GET /trips?limit=51 -> 422  OK
    {"detail": [{"type": "less_than_equal", "loc": ["query", "limit"], "msg": "Input should be less than or equal to 50", "input": "51", "ctx": {"le": 50}}]}
W14 GET /trips/22 -> 200  OK
    {"id": 22, "origin": "Pune", "destination": "Mumbai", "operator": "Highway Kings", "departure_at": "2026-12-01 18:00:00", "bus_type": "AC Seater", "fare_inr": 280, "seats_left": 35}
W14 GET /trips/999 -> 404  OK
    {"detail": "Trip not found"}
W15 GET /operator/summary as aarav -> 403  OK
    {"detail": "Insufficient permissions"}
W16 GET /operator/summary as ops.manager -> 200  OK
    {"revenue_inr": 182705, "bookings_by_status": {"confirmed": 62, "cancelled": 18, "held": 14, "completed": 16}, "busiest_route": "Goa to Mumbai", "busiest_route_seats": 38}
W17 POST /operator/release-stale-holds as ops.manager -> 200  OK
    {"released": 12, "booking_ids": [8, 11, 14, 25, 28, 58, 63, 78, 104, 105, 106, 107]}
W17 POST /operator/release-stale-holds as ops.manager -> 200  OK
    {"released": 0, "booking_ids": []}
W18 GET /operator/summary as ops.manager -> 200  OK
    {"revenue_inr": 182705, "bookings_by_status": {"confirmed": 62, "cancelled": 30, "held": 2, "completed": 16}, "busiest_route": "Goa to Mumbai", "busiest_route_seats": 34}
W19 POST /bookings as aarav body={"trip_id": 22, "seats": 3} -> 201  OK
    {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "held", "created_at": "2026-12-01 09:00:00"}
    notifications.log last line: booking 111: held 3 seat(s) for trip 22 (INR 840)
W19 GET /trips/22 -> 200  OK
    {"id": 22, "origin": "Pune", "destination": "Mumbai", "operator": "Highway Kings", "departure_at": "2026-12-01 18:00:00", "bus_type": "AC Seater", "fare_inr": 280, "seats_left": 32}
W20 POST /bookings as aarav body={"trip_id": 22, "seats": 0} -> 422  OK
    {"detail": [{"type": "greater_than_equal", "loc": ["body", "seats"], "msg": "Input should be greater than or equal to 1", "input": 0, "ctx": {"ge": 1}}]}
W20 POST /bookings as aarav body={"trip_id": 22, "seats": 7} -> 422  OK
    {"detail": [{"type": "less_than_equal", "loc": ["body", "seats"], "msg": "Input should be less than or equal to 6", "input": 7, "ctx": {"le": 6}}]}
W20 POST /bookings as aarav body={"trip_id": 999, "seats": 1} -> 404  OK
    {"detail": "Trip not found"}
W20 POST /bookings as aarav body={"trip_id": 1, "seats": 1} -> 400  OK
    {"detail": "Trip has already departed"}
W20 POST /bookings as ops.manager body={"trip_id": 22, "seats": 1} -> 403  OK
    {"detail": "Insufficient permissions"}
W20 POST /bookings body={"trip_id": 22, "seats": 1} -> 401  OK
    {"detail": "Not authenticated"}
W21 POST /bookings as aarav body={"trip_id": 15, "seats": 6} -> 201  OK
    {"id": 112, "trip_id": 15, "passenger_id": 5, "seats": 6, "amount_inr": 8940, "status": "held", "created_at": "2026-12-01 09:00:00"}
W21 POST /bookings as aarav body={"trip_id": 15, "seats": 6} -> 201  OK
    {"id": 113, "trip_id": 15, "passenger_id": 5, "seats": 6, "amount_inr": 8940, "status": "held", "created_at": "2026-12-01 09:00:00"}
W21 POST /bookings as aarav body={"trip_id": 15, "seats": 6} -> 201  OK
    {"id": 114, "trip_id": 15, "passenger_id": 5, "seats": 6, "amount_inr": 8940, "status": "held", "created_at": "2026-12-01 09:00:00"}
W21 POST /bookings as aarav body={"trip_id": 15, "seats": 6} -> 201  OK
    {"id": 115, "trip_id": 15, "passenger_id": 5, "seats": 6, "amount_inr": 8940, "status": "held", "created_at": "2026-12-01 09:00:00"}
W21 GET /trips/15 -> 200  OK
    {"id": 15, "origin": "Bengaluru", "destination": "Hyderabad", "operator": "Coastline Express", "departure_at": "2026-12-03 10:00:00", "bus_type": "AC Sleeper", "fare_inr": 1490, "seats_left": 0}
W21 POST /bookings as aarav body={"trip_id": 15, "seats": 1} -> 400  OK
    {"detail": "Only 0 seats are left on this trip"}
W22 POST /bookings/111/pay as diya -> 403  OK
    {"detail": "Not your booking"}
W22 POST /bookings/111/pay as aarav -> 200  OK
    {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "confirmed", "created_at": "2026-12-01 09:00:00"}
W22 POST /bookings/111/pay as aarav -> 400  OK
    {"detail": "Only held bookings can be paid"}
W23 GET /operator/summary as ops.manager -> 200  OK
    {"revenue_inr": 183545, "bookings_by_status": {"confirmed": 63, "cancelled": 30, "held": 6, "completed": 16}, "busiest_route": "Bengaluru to Hyderabad", "busiest_route_seats": 47}
W24 PATCH /bookings/111/status as aarav body={"status": "boarded"} -> 403  OK
    {"detail": "Insufficient permissions"}
W24 PATCH /bookings/111/status as conductor.one body={"status": "completed"} -> 400  OK
    {"detail": "Invalid status transition from confirmed to completed"}
W24 PATCH /bookings/111/status as conductor.one body={"status": "held"} -> 422  OK
    {"detail": "Status update only allows boarded or completed"}
W24 PATCH /bookings/111/status as conductor.one body={"status": "boarded"} -> 200  OK
    {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "boarded", "created_at": "2026-12-01 09:00:00"}
W24 PATCH /bookings/111/status as conductor.one body={"status": "boarded"} -> 400  OK
    {"detail": "Invalid status transition from boarded to boarded"}
W24 PATCH /bookings/111/status as conductor.one body={"status": "completed"} -> 200  OK
    {"id": 111, "trip_id": 22, "passenger_id": 5, "seats": 3, "amount_inr": 840, "status": "completed", "created_at": "2026-12-01 09:00:00"}
W24 POST /bookings/111/cancel as aarav -> 400  OK
    {"detail": "Booking cannot be cancelled in its current status"}
W25 POST /bookings/3/cancel as dev -> 200  OK
    {"id": 3, "status": "cancelled", "refund_inr": 740}
W25 POST /bookings/18/cancel as ishaan -> 200  OK
    {"id": 18, "status": "cancelled", "refund_inr": 2034}
W25 POST /bookings/1/cancel as rohan -> 200  OK
    {"id": 1, "status": "cancelled", "refund_inr": 0}
W25 POST /bookings/1/cancel as rohan -> 400  OK
    {"detail": "Booking cannot be cancelled in its current status"}
W25 POST /bookings/6/cancel as kabir -> 200  OK
    {"id": 6, "status": "cancelled", "refund_inr": 0}
W25 POST /bookings/2/cancel as rohan -> 403  OK
    {"detail": "Not your booking"}
W26 GET /bookings?status=held as ops.manager -> 200  OK
    total=5 page=1 limit=10 ids=[38, 112, 113, 114, 115]
W27 GET /bookings as aarav -> 200  OK
    total=15 page=1 limit=10 ids=[22, 27, 28, 35, 41, 62, 72, 82, 91, 106]
W27 GET /bookings as conductor.one -> 403  OK
    {"detail": "Insufficient permissions"}
W27 GET /bookings as ops.manager -> 200  OK
    total=115 page=1 limit=10 ids=[1, 2, 3, 4, 5, 6, 7, 8, 9, 10]
W28 GET /operator/summary as ops.manager -> 200  OK
    {"revenue_inr": 180771, "bookings_by_status": {"cancelled": 34, "confirmed": 59, "completed": 17, "held": 5}, "busiest_route": "Bengaluru to Hyderabad", "busiest_route_seats": 45}
After W28 ledger rows=105 refunds=14 (expected 105 and 14)

--- CORS evidence ---
OPTIONS /bookings Origin http://localhost:5500 -> 200, access-control-allow-origin: http://localhost:5500
OPTIONS /bookings Origin http://evil.test -> 400, access-control-allow-origin: None

--- Tampered token ---
GET /auth/me with altered token -> 401 {"detail": "Invalid or expired token"}
GET /docs -> 200
```

### CORS evidence
```
OPTIONS /bookings Origin http://localhost:5500 -> 200, access-control-allow-origin: http://localhost:5500
OPTIONS /bookings Origin http://evil.test -> 400, access-control-allow-origin: None
```
### Part C checkpoints
<<paste the algorithm results, timetable lists, the 7 /ai/search cases,
the advisories search results and the cosine_similarity values>>

### Frontend F1 to F10
<<paste what you observed at each step>>