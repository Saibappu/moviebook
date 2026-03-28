const root = document.documentElement;
const themeToggle = document.getElementById("themeToggle");
const header = document.getElementById("siteHeader");

const applyTheme = (theme) => {
    root.setAttribute("data-theme", theme);
    localStorage.setItem("moviebook-theme", theme);
};

applyTheme(localStorage.getItem("moviebook-theme") || "dark");

if (themeToggle) {
    themeToggle.addEventListener("click", () => {
        const nextTheme = root.getAttribute("data-theme") === "dark" ? "light" : "dark";
        applyTheme(nextTheme);
    });
}

window.addEventListener("scroll", () => {
    if (header) {
        header.classList.toggle("scrolled", window.scrollY > 24);
    }
});

document.querySelectorAll(".toast").forEach((toast, index) => {
    setTimeout(() => toast.classList.add("visible"), index * 120);
    setTimeout(() => toast.classList.remove("visible"), 3200 + (index * 120));
});
