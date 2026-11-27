const API_BASE = "http://127.0.0.1:8000";

function getTrips(queryString) {
  return fetch(API_BASE + "/trips" + queryString).then(res => res.json());
}

function postLogin(email, password) {
  return fetch(API_BASE + "/auth/login", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ email: email, password: password })
  }).then(res => res.json().then(data => ({ status: res.status, data: data })));
}

function postBooking(token, tripId) {
  return fetch(API_BASE + "/bookings", {
    method: "POST",
    headers: {
      "Content-Type": "application/json",
      "Authorization": "Bearer " + token
    },
    body: JSON.stringify({ trip_id: tripId, seats: 1 })
  }).then(res => res.json().then(data => ({ status: res.status, data: data })));
}