const canvas = document.getElementById("localSkyCanvas");
const context = canvas.getContext("2d");

const latitudeInput = document.getElementById("latitudeInput");
const longitudeInput = document.getElementById("longitudeInput");
const dateInput = document.getElementById("skyDateTime");
const loadButton = document.getElementById("loadSkyButton");
const nowButton = document.getElementById("skyNowButton");
const playButton = document.getElementById("skyPlayButton");
const speedSlider = document.getElementById("skySpeedSlider");
const speedLabel = document.getElementById("skySpeedLabel");
const zoomSlider = document.getElementById("skyZoomSlider");
const zoomLabel = document.getElementById("skyZoomLabel");
const altitudeFilter = document.getElementById("altitudeFilter");
const altitudeFilterLabel = document.getElementById("altitudeFilterLabel");
const timeline = document.getElementById("skyTimeline");
const timelineLabel = document.getElementById("skyTimelineLabel");

const visibleCount = document.getElementById("visibleCount");
const observationSummary = document.getElementById("observationSummary");
const visibleStarsCount = document.getElementById("visibleStarsCount");
const visiblePlanetsCount = document.getElementById("visiblePlanetsCount");
const moonVisibleValue = document.getElementById("moonVisibleValue");
const highestObject = document.getElementById("highestObject");
const objectList = document.getElementById("visibleObjectList");
const status = document.getElementById("localSkyStatus");

const selectedName = document.getElementById("selectedSkyObjectName");
const selectedType = document.getElementById("selectedSkyObjectType");
const selectedAltitude = document.getElementById("selectedAltitude");
const selectedAzimuth = document.getElementById("selectedAzimuth");
const selectedDirection = document.getElementById("selectedDirection");
const selectedRa = document.getElementById("selectedRa");
const selectedDec = document.getElementById("selectedDec");
const magnifyButton = document.getElementById("magnifySkyObjectButton");

const dialog = document.getElementById("skyObjectDialog");
const closeDialogButton = document.getElementById("closeSkyObjectDialog");
const dialogTitle = document.getElementById("skyObjectDialogTitle");
const dialogSubtitle = document.getElementById("skyObjectDialogSubtitle");
const dialogDetails = document.getElementById("skyObjectDialogDetails");
const localObjectVisual = document.getElementById("localObjectVisual");

let skyObjects = [];
let selectedObject = null;
let selectedDate = new Date();
let referenceDate = new Date();
let playing = false;
let hoursPerSecond = 1;
let zoom = 1;
let previousFrame = performance.now();
let previousFetch = 0;
let loading = false;

const constellationSegments = [
    ["Betelgeuse", "Rigel"],
    ["Betelgeuse", "Aldebaran"],
    ["Sirius", "Procyon"],
    ["Vega", "Deneb"],
    ["Deneb", "Altair"],
    ["Altair", "Vega"],
    ["Pollux", "Procyon"],
    ["Antares", "Spica"],
];

function toLocalInputValue(date) {
    const offset = date.getTimezoneOffset();
    return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 16);
}

function azimuthToDirection(azimuth) {
    const directions = [
        "North", "North-east", "East", "South-east",
        "South", "South-west", "West", "North-west"
    ];
    return directions[Math.round(azimuth / 45) % 8];
}

function resizeCanvas() {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(rect.width * dpr);
    canvas.height = Math.floor(rect.height * dpr);
    context.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawSky();
}

function projectObject(item) {
    const rect = canvas.getBoundingClientRect();
    const centerX = rect.width / 2;
    const centerY = rect.height / 2;
    const horizonRadius = Math.min(rect.width, rect.height) * 0.43 * zoom;

    const radial = ((90 - item.altitude_degrees) / 90) * horizonRadius;
    const angle = item.azimuth_degrees * Math.PI / 180;

    return {
        x: centerX + Math.sin(angle) * radial,
        y: centerY - Math.cos(angle) * radial,
        radius: horizonRadius,
        centerX,
        centerY,
    };
}

function drawBackground() {
    const rect = canvas.getBoundingClientRect();
    const cx = rect.width / 2;
    const cy = rect.height / 2;
    const radius = Math.min(rect.width, rect.height) * 0.43 * zoom;

    context.clearRect(0, 0, rect.width, rect.height);

    const background = context.createRadialGradient(cx, cy, 10, cx, cy, radius);
    background.addColorStop(0, "#111a38");
    background.addColorStop(0.72, "#070c20");
    background.addColorStop(1, "#02050d");

    context.fillStyle = "#02040c";
    context.fillRect(0, 0, rect.width, rect.height);

    context.beginPath();
    context.arc(cx, cy, radius, 0, Math.PI * 2);
    context.fillStyle = background;
    context.fill();

    // Altitude circles.
    for (const altitude of [0, 30, 60]) {
        const r = ((90 - altitude) / 90) * radius;
        context.beginPath();
        context.arc(cx, cy, r, 0, Math.PI * 2);
        context.strokeStyle = "rgba(255,255,255,.14)";
        context.lineWidth = altitude === 0 ? 1.6 : 1;
        context.stroke();

        context.fillStyle = "rgba(255,255,255,.55)";
        context.font = "11px system-ui";
        context.fillText(`${altitude}°`, cx + 6, cy - r + 14);
    }

    // Cardinal lines.
    for (const azimuth of [0, 45, 90, 135, 180, 225, 270, 315]) {
        const angle = azimuth * Math.PI / 180;
        context.beginPath();
        context.moveTo(cx, cy);
        context.lineTo(
            cx + Math.sin(angle) * radius,
            cy - Math.cos(angle) * radius
        );
        context.strokeStyle = "rgba(255,255,255,.09)";
        context.stroke();
    }

    const labels = [
        [0, "N"], [45, "NE"], [90, "E"], [135, "SE"],
        [180, "S"], [225, "SW"], [270, "W"], [315, "NW"]
    ];

    context.font = "bold 13px system-ui";
    context.fillStyle = "#9cc8ff";
    context.textAlign = "center";

    for (const [azimuth, label] of labels) {
        const angle = azimuth * Math.PI / 180;
        context.fillText(
            label,
            cx + Math.sin(angle) * (radius + 20),
            cy - Math.cos(angle) * (radius + 20) + 5
        );
    }

    context.font = "11px system-ui";
    context.fillStyle = "rgba(255,255,255,.65)";
    context.fillText("ZENITH", cx, cy + 4);
}

function drawConstellations() {
    const byName = new Map(skyObjects.map(item => [item.name, item]));

    context.save();
    context.strokeStyle = "rgba(122,168,255,.35)";
    context.lineWidth = 1;
    context.setLineDash([5, 5]);

    for (const [fromName, toName] of constellationSegments) {
        const from = byName.get(fromName);
        const to = byName.get(toName);
        if (!from || !to) continue;

        const fromPosition = projectObject(from);
        const toPosition = projectObject(to);

        context.beginPath();
        context.moveTo(fromPosition.x, fromPosition.y);
        context.lineTo(toPosition.x, toPosition.y);
        context.stroke();
    }

    context.restore();
}

function drawObject(item) {
    const position = projectObject(item);
    const isSelected = selectedObject?.name === item.name;

    let coreRadius = item.category === "moon" ? 7.5 : item.category === "planet" ? 5.7 : 3.5;
    coreRadius *= Math.max(0.8, Math.min(1.8, zoom));

    const color =
        item.category === "moon"
            ? "#e8e8df"
            : item.category === "planet"
                ? "#f0bb70"
                : "#dbe8ff";

    const glow = context.createRadialGradient(
        position.x,
        position.y,
        0,
        position.x,
        position.y,
        coreRadius * 4
    );
    glow.addColorStop(0, "#ffffff");
    glow.addColorStop(0.25, color);
    glow.addColorStop(1, "rgba(85,130,255,0)");

    context.beginPath();
    context.fillStyle = glow;
    context.arc(position.x, position.y, coreRadius * 4, 0, Math.PI * 2);
    context.fill();

    context.beginPath();
    context.fillStyle = color;
    context.arc(position.x, position.y, coreRadius, 0, Math.PI * 2);
    context.fill();

    if (isSelected) {
        context.beginPath();
        context.strokeStyle = "#7cb7ff";
        context.lineWidth = 2;
        context.arc(position.x, position.y, coreRadius + 7, 0, Math.PI * 2);
        context.stroke();
    }

    context.font = isSelected ? "bold 12px system-ui" : "11px system-ui";
    context.fillStyle = isSelected ? "#9cc8ff" : "#eef3ff";
    context.textAlign = "left";
    context.fillText(item.name, position.x + coreRadius + 5, position.y - coreRadius - 2);

    item.renderedX = position.x;
    item.renderedY = position.y;
    item.renderedRadius = coreRadius * 4;
}

function drawSky() {
    drawBackground();
    drawConstellations();
    skyObjects.forEach(drawObject);
}

function selectObject(item) {
    selectedObject = item;
    selectedName.textContent = item.name;
    selectedType.textContent = item.category;
    selectedAltitude.textContent = `${item.altitude_degrees.toFixed(2)}°`;
    selectedAzimuth.textContent = `${item.azimuth_degrees.toFixed(2)}°`;
    selectedDirection.textContent = azimuthToDirection(item.azimuth_degrees);
    selectedRa.textContent = `${item.right_ascension_degrees.toFixed(4)}°`;
    selectedDec.textContent = `${item.declination_degrees.toFixed(4)}°`;
    magnifyButton.disabled = false;
    drawSky();
}

function renderObjectList() {
    objectList.innerHTML = "";

    for (const item of skyObjects) {
        const button = document.createElement("button");
        button.type = "button";
        button.className = "visible-object-button";

        const main = document.createElement("span");
        main.textContent = item.name;

        const detail = document.createElement("small");
        detail.textContent =
            `${item.category} · ${item.altitude_degrees.toFixed(1)}° · ` +
            `${azimuthToDirection(item.azimuth_degrees)}`;

        button.append(main, detail);
        button.addEventListener("click", () => selectObject(item));
        objectList.appendChild(button);
    }
}

function updateSummary(data) {
    const stars = skyObjects.filter(item => item.category === "star");
    const planets = skyObjects.filter(item => item.category === "planet");
    const moon = skyObjects.some(item => item.category === "moon");
    const highest = skyObjects[0];

    visibleCount.textContent = `${data.count} objects above the selected altitude`;
    observationSummary.textContent =
        `${selectedDate.toLocaleString()} · ` +
        `${Number(latitudeInput.value).toFixed(4)}°, ${Number(longitudeInput.value).toFixed(4)}°`;

    visibleStarsCount.textContent = stars.length;
    visiblePlanetsCount.textContent = planets.length;
    moonVisibleValue.textContent = moon ? "Yes" : "No";
    highestObject.textContent = highest
        ? `${highest.name} (${highest.altitude_degrees.toFixed(1)}°)`
        : "None";
}

async function loadLocalSky(date = selectedDate, quiet = false) {
    if (loading) return;
    loading = true;

    if (!quiet) {
        status.textContent = "Calculating your local sky…";
        loadButton.disabled = true;
    }

    const latitude = Number(latitudeInput.value);
    const longitude = Number(longitudeInput.value);
    const minimumAltitude = Number(altitudeFilter.value);

    try {
        const query = new URLSearchParams({
            latitude: latitude.toString(),
            longitude: longitude.toString(),
            datetime: date.toISOString(),
            minimum_altitude: minimumAltitude.toString()
        });

        const response = await fetch(`/local-sky?${query.toString()}`);
        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Local sky calculation failed.");
        }

        const data = await response.json();
        selectedDate = new Date(data.observation_time_utc);
        skyObjects = data.objects;
        selectedObject = null;

        dateInput.value = toLocalInputValue(selectedDate);
        updateSummary(data);
        renderObjectList();
        drawSky();

        selectedName.textContent = "Select an object";
        selectedType.textContent = "";
        selectedAltitude.textContent = "—";
        selectedAzimuth.textContent = "—";
        selectedDirection.textContent = "—";
        selectedRa.textContent = "—";
        selectedDec.textContent = "—";
        magnifyButton.disabled = true;

        status.textContent =
            `${data.count} visible objects calculated successfully.`;
    } catch (error) {
        status.textContent = error.message;
        playing = false;
        playButton.textContent = "▶ Animate night";
    } finally {
        loading = false;
        loadButton.disabled = false;
    }
}

function openDialog() {
    if (!selectedObject) return;

    dialogTitle.textContent = selectedObject.name;
    dialogSubtitle.textContent =
        `${selectedObject.category} · ${selectedObject.altitude_degrees.toFixed(2)}° altitude`;

    localObjectVisual.className = `local-object-visual ${selectedObject.category}`;
    dialogDetails.textContent =
        `${selectedObject.name} is currently toward the ` +
        `${azimuthToDirection(selectedObject.azimuth_degrees)}, ` +
        `${selectedObject.altitude_degrees.toFixed(2)}° above the horizon. ` +
        `Its azimuth is ${selectedObject.azimuth_degrees.toFixed(2)}°.`;

    dialog.hidden = false;
}

function animationFrame(timestampValue) {
    const deltaSeconds = Math.min((timestampValue - previousFrame) / 1000, 0.2);
    previousFrame = timestampValue;

    if (playing) {
        selectedDate = new Date(
            selectedDate.getTime() + deltaSeconds * hoursPerSecond * 3600000
        );

        const offsetHours = (selectedDate - referenceDate) / 3600000;
        timeline.value = Math.max(-12, Math.min(12, offsetHours));
        timelineLabel.textContent =
            `${offsetHours >= 0 ? "+" : ""}${offsetHours.toFixed(2)} hours`;

        if (timestampValue - previousFetch > 250) {
            previousFetch = timestampValue;
            loadLocalSky(selectedDate, true);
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
    timelineLabel.textContent = "Reference time";
    loadLocalSky(selectedDate);
});

nowButton.addEventListener("click", () => {
    selectedDate = new Date();
    referenceDate = new Date(selectedDate);
    timeline.value = "0";
    timelineLabel.textContent = "Reference time";
    loadLocalSky(selectedDate);
});

playButton.addEventListener("click", () => {
    playing = !playing;
    playButton.textContent = playing ? "⏸ Pause" : "▶ Animate night";
});

speedSlider.addEventListener("input", () => {
    const value = Number(speedSlider.value);
    hoursPerSecond = value === 0 ? 0 : Math.sign(value) * Math.pow(2, Math.abs(value) - 1);

    speedLabel.textContent = value === 0
        ? "Paused rate"
        : `${Math.abs(hoursPerSecond)} hour${Math.abs(hoursPerSecond) === 1 ? "" : "s"}/sec${hoursPerSecond < 0 ? " backwards" : ""}`;
});

zoomSlider.addEventListener("input", () => {
    zoom = Number(zoomSlider.value);
    zoomLabel.textContent = `${zoom.toFixed(2)}×`;
    drawSky();
});

altitudeFilter.addEventListener("input", () => {
    altitudeFilterLabel.textContent = `${altitudeFilter.value}°`;
});

altitudeFilter.addEventListener("change", () => loadLocalSky(selectedDate));

timeline.addEventListener("input", () => {
    const hours = Number(timeline.value);
    selectedDate = new Date(referenceDate.getTime() + hours * 3600000);
    dateInput.value = toLocalInputValue(selectedDate);
    timelineLabel.textContent = hours === 0
        ? "Reference time"
        : `${hours > 0 ? "+" : ""}${hours.toFixed(2)} hours`;
});

timeline.addEventListener("change", () => loadLocalSky(selectedDate));

function findHit(event) {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    return skyObjects
        .map(item => ({
            item,
            distance: Math.hypot(x - item.renderedX, y - item.renderedY)
        }))
        .filter(entry => entry.distance <= entry.item.renderedRadius)
        .sort((a, b) => a.distance - b.distance)[0]?.item;
}

canvas.addEventListener("click", event => {
    const item = findHit(event);
    if (item) selectObject(item);
});

canvas.addEventListener("dblclick", event => {
    const item = findHit(event);
    if (item) {
        selectObject(item);
        openDialog();
    }
});

magnifyButton.addEventListener("click", openDialog);
closeDialogButton.addEventListener("click", () => dialog.hidden = true);
dialog.querySelector(".magnify-backdrop").addEventListener("click", () => dialog.hidden = true);
window.addEventListener("resize", resizeCanvas);

selectedDate = new Date();
referenceDate = new Date(selectedDate);
dateInput.value = toLocalInputValue(selectedDate);
resizeCanvas();
loadLocalSky(selectedDate);
requestAnimationFrame(animationFrame);
