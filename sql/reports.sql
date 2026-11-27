-- R1: Route-wise non-cancelled bookings, seats, and amount
SELECT
    r.origin,
    r.destination,
    COUNT(b.id) AS bookings,
    COALESCE(SUM(b.seats), 0) AS seats,
    COALESCE(SUM(b.amount_inr), 0) AS amount_inr
FROM routes r
JOIN trips t ON t.route_id = r.id
JOIN bookings b ON b.trip_id = t.id AND b.status != 'cancelled'
GROUP BY r.id, r.origin, r.destination;

-- R2: Bus types with total non-cancelled amount_inr > 60000
SELECT
    t.bus_type,
    SUM(b.amount_inr) AS total_amount_inr
FROM trips t
JOIN bookings b ON b.trip_id = t.id AND b.status != 'cancelled'
GROUP BY t.bus_type
HAVING SUM(b.amount_inr) > 60000;

-- R3: Trips with zero bookings of any status
SELECT
    t.id,
    r.origin,
    r.destination,
    COUNT(b.id) AS bookings
FROM trips t
JOIN routes r ON r.id = t.route_id
LEFT JOIN bookings b ON b.trip_id = t.id
GROUP BY t.id, r.origin, r.destination
HAVING COUNT(b.id) = 0;

-- R4: Held bookings created before 2026-12-01 08:45:00
SELECT
    id,
    created_at
FROM bookings
WHERE status = 'held'
  AND created_at < '2026-12-01 08:45:00';

-- R5: Ledger entries count and sum by entry_type
SELECT
    entry_type,
    COUNT(*) AS entries,
    SUM(amount_inr) AS total_amount_inr
FROM ledger
GROUP BY entry_type;