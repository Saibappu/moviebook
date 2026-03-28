const seatLayout = document.querySelector(".seat-layout");

if (seatLayout) {
    const seatGrid = document.getElementById("seatGrid");
    const selectedSeatsText = document.getElementById("selectedSeatsText");
    const selectedSeatCount = document.getElementById("selectedSeatCount");
    const totalAmount = document.getElementById("totalAmount");
    const payButton = document.getElementById("payButton");
    const lockTimer = document.getElementById("lockTimer");
    const timerText = document.getElementById("timerText");
    const seatPayload = JSON.parse(document.getElementById("seatPayload").textContent);

    const showId = seatLayout.dataset.showId;
    const showPrice = Number(seatLayout.dataset.showPrice);
    const movieTitle = seatLayout.dataset.movieTitle;
    const razorpayKey = seatLayout.dataset.razorpayKey;
    const selectedSeats = new Set();
    let lockDeadline = null;
    const sortSeats = (a, b) => a.localeCompare(b, undefined, {numeric: true});

    const renderSummary = () => {
        const seats = Array.from(selectedSeats).sort(sortSeats);
        selectedSeatsText.textContent = seats.length ? seats.join(" ") : "No seats selected";
        selectedSeatCount.textContent = String(seats.length);
        totalAmount.textContent = `INR ${seats.length * showPrice}`;
    };

    const startCountdown = (deadline) => {
        lockDeadline = new Date(deadline);
        lockTimer.classList.remove("hidden");
        const update = () => {
            const remainingMs = lockDeadline - new Date();
            if (remainingMs <= 0) {
                timerText.textContent = "00:00";
                return;
            }
            const minutes = String(Math.floor(remainingMs / 60000)).padStart(2, "0");
            const seconds = String(Math.floor((remainingMs % 60000) / 1000)).padStart(2, "0");
            timerText.textContent = `${minutes}:${seconds}`;
            window.setTimeout(update, 1000);
        };
        update();
    };

    const makeSeatButton = (seat) => {
        const button = document.createElement("button");
        button.type = "button";
        button.className = `seat seat-${seat.status}`;
        button.dataset.seatNumber = seat.seat_number;
        button.textContent = seat.seat_number;
        if (seat.seat_number.endsWith("6")) {
            button.classList.add("seat-gap");
        }
        if (seat.status === "booked" || (seat.status === "locked" && !seat.locked_by_current_user)) {
            button.disabled = true;
        }
        if (seat.locked_by_current_user) {
            button.classList.remove("seat-locked");
            button.classList.add("seat-selected");
            selectedSeats.add(seat.seat_number);
        }
        button.addEventListener("click", () => {
            if (button.disabled) {
                return;
            }
            const active = button.classList.toggle("seat-selected");
            if (active) {
                selectedSeats.add(seat.seat_number);
            } else {
                selectedSeats.delete(seat.seat_number);
            }
            renderSummary();
        });
        return button;
    };

    const syncSeatStates = (seats) => {
        seats.forEach((seat) => {
            const button = seatGrid.querySelector(`[data-seat-number="${seat.seat_number}"]`);
            if (!button) {
                return;
            }
            button.classList.remove("seat-available", "seat-booked", "seat-locked");
            button.classList.add(`seat-${seat.status}`);
            const isSelected = selectedSeats.has(seat.seat_number);
            button.disabled = seat.status === "booked" || (seat.status === "locked" && !seat.locked_by_current_user);
            if (button.disabled && isSelected && !seat.locked_by_current_user) {
                selectedSeats.delete(seat.seat_number);
                button.classList.remove("seat-selected");
            }
        });
        renderSummary();
    };

    seatPayload.forEach((seat) => seatGrid.appendChild(makeSeatButton(seat)));
    renderSummary();

    window.setInterval(async () => {
        try {
            const response = await fetch(`/seats/${showId}?format=json`);
            const data = await response.json();
            syncSeatStates(data.seats || []);
        } catch (error) {
            console.debug("Seat refresh failed", error);
        }
    }, 15000);

    payButton.addEventListener("click", async () => {
        const seats = Array.from(selectedSeats).sort();
        seats.sort(sortSeats);
        if (!seats.length) {
            window.showToast?.("Select at least one seat.", "error");
            return;
        }

        payButton.disabled = true;
        try {
            const response = await fetch("/lock-seats", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({show_id: showId, seats}),
            });
            const data = await response.json();
            if (!response.ok) {
                throw new Error(data.error || "Unable to lock seats.");
            }

            startCountdown(data.lock_until);
            window.launchRazorpayCheckout({
                bookingId: data.booking_id,
                orderId: data.order_id,
                amount: data.amount,
                keyId: razorpayKey,
                movieTitle,
                seats,
                onComplete: (success) => {
                    if (!success) {
                        payButton.disabled = false;
                    }
                },
            });
        } catch (error) {
            window.showToast?.(error.message, "error");
            payButton.disabled = false;
        }
    });
}
