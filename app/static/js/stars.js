const canvas = document.getElementById("starCanvas");
const context = canvas.getContext("2d");

const searchInput = document.getElementById("starSearch");
const searchButton = document.getElementById("starSearchButton");
const showAllButton = document.getElementById("showAllStarsButton");
const sizeSlider = document.getElementById("starSizeSlider");
const sizeLabel = document.getElementById("starSizeLabel");
const resetButton = document.getElementById("resetStarViewButton");

const nameElement = document.getElementById("selectedStarName");
const catalogueElement = document.getElementById("selectedStarCatalogue");
const raElement = document.getElementById("selectedStarRa");
const decElement = document.getElementById("selectedStarDec");
const hemisphereElement = document.getElementById("selectedStarHemisphere");
const portrait = document.getElementById("starPortrait");
const magnifyButton = document.getElementById("magnifyStarButton");
const resultsElement = document.getElementById("starResults");
const statusElement = document.getElementById("starStatus");

const dialog = document.getElementById("starDialog");
const closeDialog = document.getElementById("closeStarDialog");
const dialogTitle = document.getElementById("starDialogTitle");
const dialogCoordinates = document.getElementById("starDialogCoordinates");

let stars = [];
let selectedStar = null;
let zoom = 1;
let panX = 0;
let panY = 0;
let pointScale = 1;
let dragging = false;
let dragX = 0;
let dragY = 0;
let originalPanX = 0;
let originalPanY = 0;

function resizeCanvas() {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(rect.width * dpr);
    canvas.height = Math.floor(rect.height * dpr);
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawMap();
}

function project(star) {
    const rect = canvas.getBoundingClientRect();
    const padding = 55;

    const normalizedRa = star.right_ascension_degrees / 360;
    const normalizedDec = (90 - star.declination_degrees) / 180;

    return {
        x: padding + normalizedRa * (rect.width - padding * 2) * zoom + panX,
        y: padding + normalizedDec * (rect.height - padding * 2) * zoom + panY
    };
}

function drawMap() {
    const rect = canvas.getBoundingClientRect();
    context.clearRect(0, 0, rect.width, rect.height);

    const bg = context.createLinearGradient(0, 0, 0, rect.height);
    bg.addColorStop(0, "#0d0926");
    bg.addColorStop(1, "#05030f");
    context.fillStyle = bg;
    context.fillRect(0, 0, rect.width, rect.height);

    context.strokeStyle = "rgba(255,255,255,.11)";
    context.fillStyle = "rgba(255,255,255,.7)";
    context.font = "11px system-ui";

    for (let ra = 0; ra <= 360; ra += 60) {
        const x = 55 + (ra / 360) * (rect.width - 110) * zoom + panX;
        context.beginPath();
        context.moveTo(x, 35 + panY);
        context.lineTo(x, rect.height - 35 + panY);
        context.stroke();
        context.fillText(`${ra}° RA`, x + 4, 24 + panY);
    }

    for (let dec = -90; dec <= 90; dec += 30) {
        const y = 55 + ((90 - dec) / 180) * (rect.height - 110) * zoom + panY;
        context.beginPath();
        context.moveTo(35 + panX, y);
        context.lineTo(rect.width - 35 + panX, y);
        context.stroke();
        context.fillText(`${dec}°`, 7 + panX, y - 4);
    }

    for (const star of stars) {
        const position = project(star);
        const selected = selectedStar?.name === star.name;
        const radius = (selected ? 7 : 4.2) * pointScale;

        const glow = context.createRadialGradient(
            position.x, position.y, 0,
            position.x, position.y, radius * 3
        );
        glow.addColorStop(0, "#ffffff");
        glow.addColorStop(0.24, selected ? "#c4b5fd" : "#ece8ff");
        glow.addColorStop(1, "rgba(124,58,237,0)");

        context.beginPath();
        context.fillStyle = glow;
        context.arc(position.x, position.y, radius * 3, 0, Math.PI * 2);
        context.fill();

        context.beginPath();
        context.fillStyle = "#ffffff";
        context.arc(position.x, position.y, Math.max(1.5, radius * 0.38), 0, Math.PI * 2);
        context.fill();

        context.font = selected ? "bold 12px system-ui" : "11px system-ui";
        context.fillStyle = selected ? "#c4b5fd" : "#eef3ff";
        context.fillText(star.name, position.x + radius + 4, position.y - radius);

        star.renderedX = position.x;
        star.renderedY = position.y;
        star.renderedRadius = radius * 3;
    }
}

function selectStar(star) {
    selectedStar = star;
    nameElement.textContent = star.name;
    catalogueElement.textContent = star.catalogue;
    raElement.textContent = `${Number(star.right_ascension_degrees).toFixed(5)}°`;
    decElement.textContent = `${Number(star.declination_degrees).toFixed(5)}°`;
    hemisphereElement.textContent =
        star.declination_degrees >= 0 ? "Northern celestial hemisphere" : "Southern celestial hemisphere";

    portrait.classList.add("selected");
    magnifyButton.disabled = false;
    drawMap();
}

function renderResults() {
    resultsElement.innerHTML = "";

    for (const star of stars) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "star-result-button";
        button.textContent = star.name;
        button.addEventListener("click", () => selectStar(star));
        resultsElement.appendChild(button);
    }
}

async function loadStars(query = "") {
    statusElement.textContent = "Loading stars…";

    try {
        const response = await fetch(`/stars/search?q=${encodeURIComponent(query)}&limit=100`);
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Star search failed.");
        }

        const data = await response.json();
        stars = data.stars;
        selectedStar = null;
        magnifyButton.disabled = true;
        nameElement.textContent = stars.length ? "Select a star" : "No matching stars";
        catalogueElement.textContent = "";
        raElement.textContent = "—";
        decElement.textContent = "—";
        hemisphereElement.textContent = "—";

        renderResults();
        drawMap();
        statusElement.textContent = `${data.count} star${data.count === 1 ? "" : "s"} displayed.`;

        if (stars.length === 1) {
            selectStar(stars[0]);
        }
    } catch (error) {
        statusElement.textContent = error.message;
    }
}

function openDialog() {
    if (!selectedStar) return;
    dialogTitle.textContent = selectedStar.name;
    dialogCoordinates.textContent =
        `RA ${selectedStar.right_ascension_degrees.toFixed(5)}° · ` +
        `Dec ${selectedStar.declination_degrees.toFixed(5)}°`;
    dialog.hidden = false;
}

searchButton.addEventListener("click", () => loadStars(searchInput.value.trim()));
showAllButton.addEventListener("click", () => {
    searchInput.value = "";
    loadStars("");
});

searchInput.addEventListener("keydown", event => {
    if (event.key === "Enter") loadStars(searchInput.value.trim());
});

sizeSlider.addEventListener("input", () => {
    pointScale = Number(sizeSlider.value);
    sizeLabel.textContent = `${pointScale.toFixed(1)}×`;
    drawMap();
});

resetButton.addEventListener("click", () => {
    zoom = 1;
    panX = 0;
    panY = 0;
    drawMap();
});

canvas.addEventListener("wheel", event => {
    event.preventDefault();
    zoom = Math.min(4, Math.max(0.65, zoom * (event.deltaY < 0 ? 1.12 : 0.89)));
    drawMap();
}, { passive: false });

canvas.addEventListener("mousedown", event => {
    dragging = true;
    canvas.classList.add("dragging");
    dragX = event.clientX;
    dragY = event.clientY;
    originalPanX = panX;
    originalPanY = panY;
});

window.addEventListener("mousemove", event => {
    if (!dragging) return;
    panX = originalPanX + event.clientX - dragX;
    panY = originalPanY + event.clientY - dragY;
    drawMap();
});

window.addEventListener("mouseup", () => {
    dragging = false;
    canvas.classList.remove("dragging");
});

function findHit(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    return stars
        .map(star => ({
            star,
            distance: Math.hypot(x - star.renderedX, y - star.renderedY)
        }))
        .filter(entry => entry.distance <= entry.star.renderedRadius)
        .sort((a, b) => a.distance - b.distance)[0]?.star;
}

canvas.addEventListener("click", event => {
    if (Math.hypot(event.clientX - dragX, event.clientY - dragY) > 5) return;
    const star = findHit(event);
    if (star) selectStar(star);
});

canvas.addEventListener("dblclick", event => {
    const star = findHit(event);
    if (star) {
        selectStar(star);
        openDialog();
    }
});

magnifyButton.addEventListener("click", openDialog);
closeDialog.addEventListener("click", () => dialog.hidden = true);
dialog.querySelector(".magnify-backdrop").addEventListener("click", () => dialog.hidden = true);
window.addEventListener("resize", resizeCanvas);

resizeCanvas();
loadStars("");
