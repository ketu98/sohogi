const canvas = document.getElementById("moonCanvas");
const context = canvas.getContext("2d");

const dateInput = document.getElementById("moonDateTime");
const loadButton = document.getElementById("loadMoonButton");
const nowButton = document.getElementById("moonNowButton");
const playButton = document.getElementById("moonPlayButton");
const speedSlider = document.getElementById("moonSpeed");
const speedLabel = document.getElementById("moonSpeedLabel");
const zoomSlider = document.getElementById("moonZoom");
const zoomLabel = document.getElementById("moonZoomLabel");
const timeline = document.getElementById("moonTimeline");
const timelineLabel = document.getElementById("moonTimelineLabel");

const phaseName = document.getElementById("moonPhaseName");
const timestamp = document.getElementById("moonTimestamp");
const illumination = document.getElementById("moonIllumination");
const distance = document.getElementById("moonDistance");
const ra = document.getElementById("moonRa");
const dec = document.getElementById("moonDec");
const explanation = document.getElementById("moonExplanation");
const meterFill = document.getElementById("moonMeterFill");
const percentLabel = document.getElementById("moonPercentLabel");
const status = document.getElementById("moonStatus");
const direction = document.getElementById("moonDirection");

let selectedDate = new Date();
let referenceDate = new Date();
let moonData = null;
let playing = false;
let zoom = 1;
let daysPerSecond = 1;
let previousFrame = performance.now();
let previousFetch = 0;
let loading = false;

function toLocalInputValue(date) {
    const offset = date.getTimezoneOffset();
    return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 16);
}

function resizeCanvas() {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(rect.width * dpr);
    canvas.height = Math.floor(rect.height * dpr);
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawMoon();
}

function drawMoon() {
    const rect = canvas.getBoundingClientRect();
    context.clearRect(0, 0, rect.width, rect.height);

    const background = context.createRadialGradient(
        rect.width / 2,
        rect.height / 2,
        10,
        rect.width / 2,
        rect.height / 2,
        Math.max(rect.width, rect.height) / 2
    );
    background.addColorStop(0, "#15203d");
    background.addColorStop(1, "#02050f");
    context.fillStyle = background;
    context.fillRect(0, 0, rect.width, rect.height);

    for (let i = 0; i < 100; i++) {
        const x = (i * 83.17) % rect.width;
        const y = (i * 47.61) % rect.height;
        context.globalAlpha = 0.25 + (i % 5) * 0.12;
        context.fillStyle = "#ffffff";
        context.fillRect(x, y, i % 3 === 0 ? 1.5 : 1, i % 3 === 0 ? 1.5 : 1);
    }
    context.globalAlpha = 1;

    const cx = rect.width / 2;
    const cy = rect.height / 2;
    const radius = Math.min(rect.width, rect.height) * 0.28 * zoom;

    context.save();
    context.beginPath();
    context.arc(cx, cy, radius, 0, Math.PI * 2);
    context.clip();

    const lunarGradient = context.createRadialGradient(
        cx - radius * 0.32,
        cy - radius * 0.32,
        radius * 0.12,
        cx,
        cy,
        radius
    );
    lunarGradient.addColorStop(0, "#f5f3e8");
    lunarGradient.addColorStop(0.55, "#c9c8c0");
    lunarGradient.addColorStop(1, "#6d7078");
    context.fillStyle = lunarGradient;
    context.fillRect(cx - radius, cy - radius, radius * 2, radius * 2);

    // Deterministic crater texture.
    const craters = [
        [-0.35, -0.2, 0.11], [0.25, -0.34, 0.08], [0.32, 0.19, 0.13],
        [-0.18, 0.35, 0.09], [0.02, -0.02, 0.07], [-0.48, 0.25, 0.055],
        [0.48, -0.02, 0.06], [-0.1, -0.48, 0.045]
    ];
    for (const [x, y, r] of craters) {
        context.beginPath();
        context.fillStyle = "rgba(75,78,85,.28)";
        context.arc(cx + x * radius, cy + y * radius, r * radius, 0, Math.PI * 2);
        context.fill();
    }

    if (moonData) {
        const fraction = moonData.illuminated_fraction;
        const waxing = moonData.waxing;

        // Draw the dark hemisphere and shape the terminator using an ellipse.
        context.fillStyle = "rgba(1,3,9,.91)";
        context.fillRect(cx - radius, cy - radius, radius * 2, radius * 2);

        context.globalCompositeOperation = "destination-out";
        context.beginPath();

        const illuminatedWidth = Math.max(0.01, fraction) * radius * 2;
        if (waxing) {
            context.ellipse(
                cx + radius - illuminatedWidth / 2,
                cy,
                illuminatedWidth / 2,
                radius,
                0,
                0,
                Math.PI * 2
            );
        } else {
            context.ellipse(
                cx - radius + illuminatedWidth / 2,
                cy,
                illuminatedWidth / 2,
                radius,
                0,
                0,
                Math.PI * 2
            );
        }
        context.fill();
        context.globalCompositeOperation = "source-over";
    }

    context.restore();

    context.beginPath();
    context.arc(cx, cy, radius, 0, Math.PI * 2);
    context.strokeStyle = "rgba(240,244,255,.55)";
    context.lineWidth = 1.5;
    context.stroke();
}

async function loadMoon(date = selectedDate, quiet = false) {
    if (loading) return;
    loading = true;

    if (!quiet) {
        status.textContent = "Calculating lunar state…";
        loadButton.disabled = true;
    }

    try {
        const response = await fetch(`/moon?datetime=${encodeURIComponent(date.toISOString())}`);
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Moon calculation failed.");
        }

        moonData = await response.json();
        selectedDate = new Date(moonData.observation_time_utc);
        dateInput.value = toLocalInputValue(selectedDate);

        phaseName.textContent = moonData.phase_name;
        timestamp.textContent = selectedDate.toLocaleString();
        illumination.textContent = `${moonData.illumination_percent.toFixed(2)}%`;
        distance.textContent = `${Number(moonData.distance_from_earth_km).toLocaleString()} km`;
        ra.textContent = `${moonData.right_ascension_degrees.toFixed(4)}°`;
        dec.textContent = `${moonData.declination_degrees.toFixed(4)}°`;
        percentLabel.textContent = `${moonData.illumination_percent.toFixed(1)}%`;
        meterFill.style.width = `${moonData.illumination_percent}%`;
        direction.textContent = moonData.waxing
            ? "Waxing: illuminated area increasing"
            : "Waning: illuminated area decreasing";

        explanation.textContent =
            `${moonData.phase_name} with ${moonData.illumination_percent.toFixed(1)}% ` +
            `of the visible lunar disc illuminated. The Moon is approximately ` +
            `${Number(moonData.distance_from_earth_km).toLocaleString()} kilometres from Earth.`;

        status.textContent = "Lunar view updated successfully.";
        drawMoon();
    } catch (error) {
        status.textContent = error.message;
        playing = false;
        playButton.textContent = "▶ Animate";
    } finally {
        loading = false;
        loadButton.disabled = false;
    }
}

function animationFrame(timestampValue) {
    const deltaSeconds = Math.min((timestampValue - previousFrame) / 1000, 0.2);
    previousFrame = timestampValue;

    if (playing) {
        selectedDate = new Date(
            selectedDate.getTime() + deltaSeconds * daysPerSecond * 86400000
        );

        if (timestampValue - previousFetch > 220) {
            previousFetch = timestampValue;
            loadMoon(selectedDate, true);
        }
    }

    requestAnimationFrame(animationFrame);
}

loadButton.addEventListener("click", () => {
    const value = new Date(dateInput.value);
    if (Number.isNaN(value.getTime())) {
        status.textContent = "Select a valid date and time.";
        return;
    }

    selectedDate = value;
    referenceDate = new Date(value);
    timeline.value = "0";
    timelineLabel.textContent = "Reference date";
    loadMoon(selectedDate);
});

nowButton.addEventListener("click", () => {
    selectedDate = new Date();
    referenceDate = new Date(selectedDate);
    timeline.value = "0";
    timelineLabel.textContent = "Reference date";
    loadMoon(selectedDate);
});

playButton.addEventListener("click", () => {
    playing = !playing;
    playButton.textContent = playing ? "⏸ Pause" : "▶ Animate";
});

speedSlider.addEventListener("input", () => {
    const value = Number(speedSlider.value);
    daysPerSecond = value === 0 ? 0 : Math.sign(value) * Math.pow(2, Math.abs(value) - 1);
    speedLabel.textContent = value === 0
        ? "Paused rate"
        : `${Math.abs(daysPerSecond)} day${Math.abs(daysPerSecond) === 1 ? "" : "s"}/sec${daysPerSecond < 0 ? " backwards" : ""}`;
});

zoomSlider.addEventListener("input", () => {
    zoom = Number(zoomSlider.value);
    zoomLabel.textContent = `${zoom.toFixed(2)}×`;
    drawMoon();
});

timeline.addEventListener("input", () => {
    const days = Number(timeline.value);
    selectedDate = new Date(referenceDate.getTime() + days * 86400000);
    dateInput.value = toLocalInputValue(selectedDate);
    timelineLabel.textContent = days === 0
        ? "Reference date"
        : `${days > 0 ? "+" : ""}${days} days`;
});

timeline.addEventListener("change", () => loadMoon(selectedDate));
window.addEventListener("resize", resizeCanvas);

selectedDate = new Date();
referenceDate = new Date(selectedDate);
dateInput.value = toLocalInputValue(selectedDate);
resizeCanvas();
loadMoon(selectedDate);
requestAnimationFrame(animationFrame);
