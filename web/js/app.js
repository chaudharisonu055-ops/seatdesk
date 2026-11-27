const TOKEN_KEY = "seatdesk_token";

const loginForm = document.getElementById("login-form");
const emailInput = document.getElementById("email");
const passwordInput = document.getElementById("password");

const searchForm = document.getElementById("search-form");
const originInput = document.getElementById("origin");
const destinationInput = document.getElementById("destination");
const maxFareInput = document.getElementById("max-fare");

const messageEl = document.getElementById("message");
const tripListEl = document.getElementById("trip-list");

function setMessage(text) {
  messageEl.textContent = text;
}

function isPositiveWholeNumber(val) {
  return /^[1-9]\d*$/.test(val);
}

function getSearchParams() {
  return {
    origin: originInput.value.trim(),
    destination: destinationInput.value.trim(),
    maxFare: maxFareInput.value.trim(),
  };
}

function renderTrips(items) {
  tripListEl.textContent = "";

  if (!items || items.length === 0) {
    const emptyP = document.createElement("p");
    emptyP.className = "empty";
    emptyP.textContent = "No trips found";
    tripListEl.appendChild(emptyP);
    return;
  }

  items.forEach((trip) => {
    const article = document.createElement("article");
    article.className = "trip-card";

    const title = document.createElement("h3");
    title.textContent = `${trip.origin} to ${trip.destination}`;

    const opBus = document.createElement("p");
    opBus.textContent = `${trip.operator} · ${trip.bus_type}`;

    const dep = document.createElement("p");
    dep.textContent = trip.departure_at;

    const fare = document.createElement("p");
    fare.textContent = `INR ${trip.fare_inr}`;

    const seats = document.createElement("p");
    seats.textContent = `${trip.seats_left} seats left`;

    const bookBtn = document.createElement("button");
    bookBtn.type = "button";
    bookBtn.className = "book-btn";
    bookBtn.setAttribute("data-trip-id", String(trip.id));
    bookBtn.textContent = "Book";

    article.appendChild(title);
    article.appendChild(opBus);
    article.appendChild(dep);
    article.appendChild(fare);
    article.appendChild(seats);
    article.appendChild(bookBtn);

    tripListEl.appendChild(article);
  });
}

function loadTrips(updateMessageOnSuccess) {
  const params = getSearchParams();
  if (params.maxFare !== "" && !isPositiveWholeNumber(params.maxFare)) {
    if (updateMessageOnSuccess) {
      setMessage("Max fare must be a positive whole number");
    }
    return;
  }

  fetchTrips(params)
    .then((res) => res.json().then((data) => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
      if (!ok) {
        if (updateMessageOnSuccess) {
          setMessage(typeof data.detail === "string" ? data.detail : "Could not load trips");
        }
        return;
      }
      renderTrips(data.items || []);
      if (updateMessageOnSuccess) {
        setMessage(`${data.total} trips found`);
      }
    })
    .catch(() => {
      if (updateMessageOnSuccess) {
        setMessage("Could not reach SeatDesk");
      }
    });
}

searchForm.addEventListener("submit", (event) => {
  event.preventDefault();
  loadTrips(true);
});

loginForm.addEventListener("submit", (event) => {
  event.preventDefault();
  const email = emailInput.value.trim();
  const password = passwordInput.value;

  loginUser(email, password)
    .then((res) => res.json().then((data) => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
      if (ok && data.access_token) {
        localStorage.setItem(TOKEN_KEY, data.access_token);
        setMessage(`Logged in as ${email}`);
      } else {
        setMessage(typeof data.detail === "string" ? data.detail : "Login failed");
      }
    })
    .catch(() => {
      setMessage("Could not reach SeatDesk");
    });
});

tripListEl.addEventListener("click", (event) => {
  const btn = event.target.closest(".book-btn");
  if (!btn || !tripListEl.contains(btn)) {
    return;
  }

  const token = localStorage.getItem(TOKEN_KEY);
  if (!token) {
    setMessage("Please log in first");
    return;
  }

  const tripId = Number(btn.getAttribute("data-trip-id"));
  createBooking(tripId, 1, token)
    .then((res) => res.json().then((data) => ({ ok: res.ok, data })))
    .then(({ ok, data }) => {
      if (ok) {
        const bookingMsg = `Seat held: booking #${data.id}, INR ${data.amount_inr}`;
        loadTrips(false);
        setMessage(bookingMsg);
      } else {
        setMessage(typeof data.detail === "string" ? data.detail : "Booking failed");
      }
    })
    .catch(() => {
      setMessage("Could not reach SeatDesk");
    });
});

loadTrips(true);