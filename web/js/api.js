const API_BASE = "http://127.0.0.1:8000";

function fetchTrips(params) {
  const queryParts = [];
  if (params.origin) {
    queryParts.push("origin=" + encodeURIComponent(params.origin));
  }
  if (params.destination) {
    queryParts.push("destination=" + encodeURIComponent(params.destination));
  }
  if (params.maxFare) {
    queryParts.push("max_fare=" + encodeURIComponent(params.maxFare));
  }
  const qs = queryParts.length > 0 ? "?" + queryParts.join("&") : "";
  return fetch(`${API_BASE}/trips${qs}`);
}

function loginUser(email, password) {
  return fetch(`${API_BASE}/auth/login`, {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email, password }),
  });
}

function createBooking(tripId, seats, token) {
  return fetch(`${API_BASE}/bookings`, {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      Authorization: `Bearer ${token}`,
    },
    body: JSON.stringify({ trip_id: tripId, seats }),
  });
}