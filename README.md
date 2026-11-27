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
<<paste the output of each query from sql/reports.sql>>

R3 interpretation: an INNER JOIN between trips and bookings returns 46 rows, the trips
with at least one booking. COUNT(*) would report 1 for each of the four empty trips,
because the LEFT JOIN produces one row full of NULLs for them and COUNT(*) counts that row.

### Reference walkthrough W01 to W28
<<paste status and key values for each step>>

### CORS evidence
<<paste the OPTIONS /bookings output for Origin http://localhost:5500 and for http://evil.test>>

### Part C checkpoints
<<paste the algorithm results, timetable lists, the 7 /ai/search cases,
the advisories search results and the cosine_similarity values>>

### Frontend F1 to F10
<<paste what you observed at each step>>