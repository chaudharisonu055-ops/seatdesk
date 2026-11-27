const loginForm = document.getElementById("login-form");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");
const searchForm = document.getElementById("search-form");
const originInput = document.getElementById("origin");
const destinationInput = document.getElementById("destination");
const maxFareInput = document.getElementById("max-fare");
const message = document.getElementById("message");
const tripList = document.getElementById("trip-list");

function buildQuery() {
  const parts = [];
  const fields = [
    ["origin", originInput.value.trim()],
    ["destination", destinationInput.value.trim()],
    ["max_fare", maxFareInput.value.trim()]
  ];
  fields.forEach(function (f) {
    if (f[1] !== "") {
      parts.push(f[0] + "=" + encodeURIComponent(f[1]));
    }
  });
  return parts.length ? "?" + parts.join("&") : "";
}

function renderTrips(items) {
  tripList.textContent = "";
  if (items.length === 0) {
    const empty = document.createElement("p");
    empty.className = "empty";
    empty.textContent = "No trips found";
    tripList.appendChild(empty);
    return;
  }
  items.forEach(function (trip) {
    const card = document.createElement("article");
    card.className = "trip-card";

    const title = document.createElement("h3");
    title.textContent = trip.origin + " to " + trip.destination;
    card.appendChild(title);

    const lines = [
      trip.operator + " - " + trip.bus_type,
      trip.departure_at,
      "INR " + trip.fare_inr,
      trip.seats_left + " seats left"
    ];
    lines.forEach(function (text) {
      const p = document.createElement("p");
      p.textContent = text;
      card.appendChild(p);
    });

    const btn = document.createElement("button");
    btn.className = "book-btn";
    btn.setAttribute("data-trip-id", trip.id);
    btn.textContent = "Book";
    card.appendChild(btn);

    tripList.appendChild(card);
  });
}

// showCount=false -> booking ke baad reload, message overwrite nahi hoga
function loadTrips(showCount) {
  const maxFare = maxFareInput.value.trim();
  if (maxFare !== "" && !/^[1-9][0-9]*$/.test(maxFare)) {
    message.textContent = "Max fare must be a positive whole number";
    return Promise.resolve();
  }
  return getTrips(buildQuery())
    .then(function (data) {
      renderTrips(data.items);
      if (showCount) {
        message.textContent = data.total + " trips found";
      }
    })
    .catch(function () {
      message.textContent = "Could not reach SeatDesk";
    });
}

searchForm.addEventListener("submit", function (event) {
  event.preventDefault();
  loadTrips(true);
});

loginForm.addEventListener("submit", function (event) {
  event.preventDefault();
  const email = emailInput.value.trim();
  postLogin(email, passwordInput.value)
    .then(function (result) {
      if (result.status === 200) {
        localStorage.setItem("seatdesk_token", result.data.access_token);
        message.textContent = "Logged in as ";
        const small = document.createElement("small");
        small.textContent = email;
        message.appendChild(small);
      } else if (typeof result.data.detail === "string") {
        message.textContent = result.data.detail;
      } else {
        message.textContent = "Login failed";
      }
    })
    .catch(function () {
      message.textContent = "Could not reach SeatDesk";
    });
});

// ek hi listener poori list par (event delegation)
tripList.addEventListener("click", function (event) {
  if (!event.target.classList.contains("book-btn")) {
    return;
  }
  const tripId = Number(event.target.getAttribute("data-trip-id"));
  const token = localStorage.getItem("seatdesk_token");
  if (!token) {
    message.textContent = "Please log in first";
    return;
  }
  postBooking(token, tripId)
    .then(function (result) {
      if (result.status === 201) {
        const text = "Seat held: booking #" + result.data.id +
                     ", INR " + result.data.amount_inr;
        return loadTrips(false).then(function () {
          message.textContent = text;
        });
      }
      if (typeof result.data.detail === "string") {
        message.textContent = result.data.detail;
      }
    })
    .catch(function () {
      message.textContent = "Could not reach SeatDesk";
    });
});

loadTrips(true);