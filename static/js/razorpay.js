window.showToast = (message, type = "info") => {
    const stack = document.querySelector(".toast-stack");
    if (!stack) {
        return;
    }
    const toast = document.createElement("div");
    toast.className = `toast toast-${type} visible`;
    toast.textContent = message;
    stack.appendChild(toast);
    setTimeout(() => toast.classList.remove("visible"), 3000);
    setTimeout(() => toast.remove(), 3600);
};

window.launchRazorpayCheckout = ({bookingId, orderId, amount, keyId, movieTitle, seats, onComplete}) => {
    if (!window.Razorpay) {
        window.showToast("Razorpay checkout failed to load.", "error");
        return;
    }

    const options = {
        key: keyId,
        amount,
        currency: "INR",
        name: "MovieBook",
        description: `${movieTitle} • ${seats.join(" ")}`,
        order_id: orderId,
        handler: async (response) => {
            const result = await fetch("/confirm", {
                method: "POST",
                headers: {"Content-Type": "application/json"},
                body: JSON.stringify({
                    booking_id: bookingId,
                    razorpay_order_id: response.razorpay_order_id,
                    razorpay_payment_id: response.razorpay_payment_id,
                    razorpay_signature: response.razorpay_signature,
                }),
            });
            const data = await result.json();
            if (!result.ok) {
                window.showToast(data.error || "Payment verification failed.", "error");
                onComplete?.(false);
                return;
            }
            onComplete?.(true);
            window.location.href = data.redirect_url;
        },
        modal: {
            ondismiss: () => {
                onComplete?.(false);
                window.showToast("Payment cancelled. Your seats remain locked briefly.", "info");
            },
        },
        theme: {
            color: "#e50914",
        },
    };

    const checkout = new Razorpay(options);
    checkout.open();
};
