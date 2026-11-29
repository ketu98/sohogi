const canvas = document.getElementById("solarCanvas");
const context = canvas.getContext("2d");

const dateTimeControl = document.getElementById("dateTimeControl");
const loadPositionsButton = document.getElementById("loadPositionsButton");
const nowButton = document.getElementById("nowButton");
const playButton = document.getElementById("playButton");
const speedSlider = document.getElementById("speedSlider");
const speedValue = document.getElementById("speedValue");
const zoomSlider = document.getElementById("zoomSlider");
const zoomValue = document.getElementById("zoomValue");
const timeScrubber = document.getElementById("timeScrubber");
const scrubberValue = document.getElementById("scrubberValue");
const resetViewButton = document.getElementById("resetViewButton");
const objectPicker = document.getElementById("objectPicker");
const focusButton = document.getElementById("focusButton");
const magnifyButton = document.getElementById("magnifyButton");
const statusMessage = document.getElementById("statusMessage");

const objectName = document.getElementById("objectName");
const objectType = document.getElementById("objectType");
const currentDistance = document.getElementById("currentDistance");
const distanceFromSun = document.getElementById("distanceFromSun");
const orbitalPeriod = document.getElementById("orbitalPeriod");
const diameter = document.getElementById("diameter");
const moonCount = document.getElementById("moonCount");
const objectDescription = document.getElementById("objectDescription");
const objectSphere = document.getElementById("objectSphere");

const magnifyDialog = document.getElementById("magnifyDialog");
const closeMagnifyButton = document.getElementById("closeMagnifyButton");
const magnifyTitle = document.getElementById("magnifyTitle");
const magnifySubtitle = document.getElementById("magnifySubtitle");
const magnifiedObject = document.getElementById("magnifiedObject");
const magnifyDescription = document.getElementById("magnifyDescription");

const metadata = {
    Sun: ["Star", 25, "#ffbd45", "Solar-system centre", "27-day equatorial rotation", "1.39 million km", "8 planets", "The star at the centre of our Solar System.", "sun"],
    Mercury: ["Rocky planet", 5, "#aca49d", "57.9 million km", "88 Earth days", "4,879 km", "0 moons", "The closest planet to the Sun.", "mercury"],
    Venus: ["Rocky planet", 7, "#dca85c", "108.2 million km", "224.7 Earth days", "12,104 km", "0 moons", "A cloud-covered world with an extreme greenhouse effect.", "venus"],
    Earth: ["Rocky planet", 8, "#4b92ff", "149.6 million km", "365.25 Earth days", "12,742 km", "1 moon", "The only known world with confirmed life and stable surface oceans.", "earth"],
    Mars: ["Rocky planet", 6, "#d95a3d", "227.9 million km", "687 Earth days", "6,779 km", "2 moons", "A cold desert world with ancient river valleys and polar ice.", "mars"],
    Jupiter: ["Gas giant", 15, "#d8ae80", "778.5 million km", "11.86 Earth years", "139,820 km", "More than 90 moons", "The largest planet in the Solar System.", "jupiter"],
    Saturn: ["Gas giant", 13, "#e5c98d", "1.43 billion km", "29.45 Earth years", "116,460 km", "More than 140 moons", "A gas giant with an extensive ring system.", "saturn"],
    Uranus: ["Ice giant", 10, "#7fd4da", "2.87 billion km", "84 Earth years", "50,724 km", "27 known moons", "An ice giant that rotates on its side.", "uranus"],
    Neptune: ["Ice giant", 10, "#3d6ee8", "4.50 billion km", "164.8 Earth years", "49,244 km", "14 known moons", "A distant ice giant with exceptionally fast winds.", "neptune"],
    Moon: ["Natural satellite", 6, "#d7d9df", "Orbits Earth", "27.3 Earth days", "3,475 km", "Parent: Earth", "Earth's natural satellite.", "moon"],
    Sirius: ["Star", 8, "#b6d5ff", "8.6 light-years from Earth", "Not applicable", "About 2.4 million km", "Sirius system", "The brightest star in Earth's night sky.", "sirius"],
    ISS: ["Space station", 7, "#eef2ff", "Low Earth orbit", "About 90 minutes", "About 109 m wide", "Parent: Earth", "Illustrative marker. Live tracking requires current TLE orbital data.", "iss"],
    Hubble: ["Space telescope", 7, "#eef2ff", "Low Earth orbit", "About 95 minutes", "13.2 m long", "Parent: Earth", "Illustrative marker. Live tracking requires current orbital elements.", "hubble"],
    "Voyager 1": ["Interstellar probe", 6, "#eef2ff", "Beyond major planets", "Escaping the Solar System", "About 3.7 m", "Parent: Sun", "Educational directional marker, not a live navigation position.", "voyager"]
};

const averageOrbits = [
    ["Mercury", .39], ["Venus", .72], ["Earth", 1], ["Mars", 1.52],
    ["Jupiter", 5.2], ["Saturn", 9.58], ["Uranus", 19.2], ["Neptune", 30.05]
];

let bodies = [];
let selectedName = "Earth";
let selectedDate = new Date();
let referenceDate = new Date();
let playing = false;
let animationRateDaysPerSecond = 1;
let lastAnimationFrame = performance.now();
let lastPositionFetch = 0;
let fetching = false;

let centerX = 0;
let centerY = 0;
let baseRadius = 1;
let zoom = 1;
let panX = 0;
let panY = 0;
let dragging = false;
let dragStartX = 0;
let dragStartY = 0;
let startPanX = 0;
let startPanY = 0;
let stars = [];

function toLocalInputValue(date) {
    const offset = date.getTimezoneOffset();
    return new Date(date.getTime() - offset * 60000).toISOString().slice(0, 16);
}

function compressedRadius(distanceAu) {
    return Math.sqrt(distanceAu / 30.05) * baseRadius * zoom;
}

function getBodyByName(name) {
    return bodies.find(body => body.name === name);
}

function addExtendedObjects() {
    const realMoon = getBodyByName("Moon");
    const earth = getBodyByName("Earth");
    const earthX = earth?.x_au ?? 1;
    const earthY = earth?.y_au ?? 0;

    bodies = bodies.filter(body =>
        !["Sirius", "ISS", "Hubble", "Voyager 1"].includes(body.name)
    );

    if (realMoon) {
        realMoon.position_source = "Astropy ephemeris";
        realMoon.illustrative = false;
    }

    bodies.push(
        {
            name: "Sirius",
            screenAnchor: { x: .84, y: .16 },
            distance_au: null,
            illustrative: true,
            position_source: "Starter star catalogue"
        },
        {
            name: "ISS",
            x_au: earthX + .035,
            y_au: earthY + .018,
            distance_au: 1,
            illustrative: true,
            position_source: "Loading live TLE"
        },
        {
            name: "Hubble",
            x_au: earthX - .045,
            y_au: earthY - .025,
            distance_au: 1,
            illustrative: true,
            position_source: "Loading live TLE"
        },
        {
            name: "Voyager 1",
            x_au: 36,
            y_au: -23,
            distance_au: 43,
            illustrative: true,
            position_source: "Educational marker"
        }
    );
}

async function updateSatelliteMarker(key, displayName) {
    const earth = getBodyByName("Earth");
    const marker = getBodyByName(displayName);
    if (!earth || !marker) return;

    try {
        const response = await fetch(
            `/satellites/${key}/position?datetime=${encodeURIComponent(selectedDate.toISOString())}`
        );
        if (!response.ok) return;

        const data = await response.json();
        const vector = data.geocentric_position_km;
        const angle = Math.atan2(vector.y, vector.x);
        const visualOffset = displayName === "ISS" ? .04 : .055;

        marker.x_au = earth.x_au + Math.cos(angle) * visualOffset;
        marker.y_au = earth.y_au + Math.sin(angle) * visualOffset;
        marker.illustrative = false;
        marker.position_source = data.position_source;
        marker.live_details = data;
        drawScene();
    } catch {
        marker.position_source = "Live feed unavailable; fallback marker";
    }
}

async function refreshLiveObjects() {
    await Promise.allSettled([
        updateSatelliteMarker("iss", "ISS"),
        updateSatelliteMarker("hubble", "Hubble")
    ]);
}

function resizeCanvas() {
    const rect = canvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    canvas.width = Math.floor(rect.width * dpr);
    canvas.height = Math.floor(rect.height * dpr);
    context.setTransform(dpr, 0, 0, dpr, 0, 0);

    centerX = rect.width / 2;
    centerY = rect.height / 2;
    baseRadius = Math.min(rect.width, rect.height) * .42;

    stars = Array.from({ length: 210 }, () => ({
        x: Math.random() * rect.width,
        y: Math.random() * rect.height,
        radius: Math.random() * 1.4 + .2,
        alpha: Math.random() * .75 + .2
    }));

    drawScene();
}

function drawBackground() {
    const rect = canvas.getBoundingClientRect();
    context.clearRect(0, 0, rect.width, rect.height);
    for (const star of stars) {
        context.beginPath();
        context.globalAlpha = star.alpha;
        context.fillStyle = "#fff";
        context.arc(star.x, star.y, star.radius, 0, Math.PI * 2);
        context.fill();
    }
    context.globalAlpha = 1;
}

function drawOrbits() {
    for (const [, distance] of averageOrbits) {
        context.beginPath();
        context.strokeStyle = "rgba(255,255,255,.11)";
        context.arc(centerX + panX, centerY + panY, compressedRadius(distance), 0, Math.PI * 2);
        context.stroke();
    }
}

function projectedPosition(body) {
    const rect = canvas.getBoundingClientRect();

    if (body.screenAnchor) {
        return { x: rect.width * body.screenAnchor.x, y: rect.height * body.screenAnchor.y };
    }

    if (body.name === "Sun") {
        return { x: centerX + panX, y: centerY + panY };
    }

    const planar = Math.hypot(body.x_au, body.y_au);
    const angle = Math.atan2(body.y_au, body.x_au);
    const radius = compressedRadius(Math.min(planar, 30.05));

    return {
        x: centerX + panX + Math.cos(angle) * radius,
        y: centerY + panY + Math.sin(angle) * radius
    };
}

function drawHumanObject(body, position, radius) {
    context.save();
    context.translate(position.x, position.y);
    context.strokeStyle = "#edf2ff";
    context.fillStyle = "#8da7d8";
    context.lineWidth = 1.5;

    context.fillRect(-radius * .45, -radius * .3, radius * .9, radius * .6);
    context.fillRect(-radius * 1.5, -radius * .18, radius * .85, radius * .36);
    context.fillRect(radius * .65, -radius * .18, radius * .85, radius * .36);
    context.strokeRect(-radius * .45, -radius * .3, radius * .9, radius * .6);
    context.restore();
}

function drawBody(body) {
    const item = metadata[body.name];
    if (!item) return;

    const [type, radius, color] = item;
    const position = projectedPosition(body);
    const displayRadius = Math.max(4, radius * Math.min(Math.max(zoom ** .25, .8), 1.8));

    if (["ISS", "Hubble", "Voyager 1"].includes(body.name)) {
        drawHumanObject(body, position, displayRadius);
    } else {
        const gradient = context.createRadialGradient(
            position.x - displayRadius * .35,
            position.y - displayRadius * .35,
            displayRadius * .1,
            position.x,
            position.y,
            displayRadius
        );
        gradient.addColorStop(0, "#fff");
        gradient.addColorStop(.22, color);
        gradient.addColorStop(1, "#111522");

        context.beginPath();
        context.fillStyle = gradient;
        context.arc(position.x, position.y, displayRadius, 0, Math.PI * 2);
        context.fill();
    }

    if (body.name === selectedName) {
        context.beginPath();
        context.strokeStyle = "#7cb7ff";
        context.lineWidth = 2;
        context.arc(position.x, position.y, displayRadius + 8, 0, Math.PI * 2);
        context.stroke();
    }

    context.font = "12px system-ui";
    context.fillStyle = "#f6f8ff";
    context.textAlign = "center";
    context.fillText(
        body.illustrative ? `${body.name}*` : body.name,
        position.x,
        position.y + displayRadius + 17
    );

    body.renderedX = position.x;
    body.renderedY = position.y;
    body.renderedRadius = Math.max(displayRadius, 11);
}

function drawScene() {
    drawBackground();
    drawOrbits();
    bodies.forEach(drawBody);
}

function selectObject(name) {
    const body = getBodyByName(name);
    const item = metadata[name];
    if (!item) return;

    selectedName = name;
    objectPicker.value = name;

    objectName.textContent = name;
    objectType.textContent = item[0];
    currentDistance.textContent =
        body?.distance_au == null
            ? (body?.position_source || "Not represented in AU")
            : body.illustrative
                ? `Illustrative — ${body.position_source || "educational marker"}`
                : `${Number(body.distance_au).toFixed(4)} AU`;

    distanceFromSun.textContent = item[3];
    orbitalPeriod.textContent = item[4];
    diameter.textContent = item[5];
    moonCount.textContent = item[6];
    objectDescription.textContent = item[7];
    objectSphere.className = `object-sphere ${item[8]}`;

    drawScene();
}

function populateObjectPicker() {
    objectPicker.innerHTML = "";
    for (const name of Object.keys(metadata)) {
        const option = document.createElement("option");
        option.value = name;
        option.textContent = name;
        objectPicker.appendChild(option);
    }
    objectPicker.value = selectedName;
}

async function loadPositions(date = selectedDate, quiet = false) {
    if (fetching) return;
    fetching = true;

    if (!quiet) {
        statusMessage.textContent = "Calculating positions…";
        loadPositionsButton.disabled = true;
    }

    try {
        const response = await fetch(
            `/solar-system/positions?datetime=${encodeURIComponent(date.toISOString())}`
        );

        if (!response.ok) {
            const error = await response.json();
            throw new Error(error.detail || "Position calculation failed.");
        }

        const data = await response.json();
        selectedDate = new Date(data.observation_time_utc);
        bodies = data.positions;
        addExtendedObjects();
        refreshLiveObjects();
        dateTimeControl.value = toLocalInputValue(selectedDate);

        const dayOffset = Math.round((selectedDate - referenceDate) / 86400000);
        timeScrubber.value = Math.max(-3650, Math.min(3650, dayOffset));
        scrubberValue.textContent =
            dayOffset === 0 ? "Reference date" : `${dayOffset > 0 ? "+" : ""}${dayOffset} days`;

        selectObject(selectedName);
        statusMessage.textContent =
            `Showing ${selectedDate.toLocaleString()}. Objects marked * are illustrative.`;
    } catch (error) {
        statusMessage.textContent = error.message;
        playing = false;
        playButton.textContent = "▶ Play";
    } finally {
        fetching = false;
        loadPositionsButton.disabled = false;
    }
}

function focusSelected() {
    const body = getBodyByName(selectedName);
    if (!body) return;
    const position = projectedPosition(body);
    panX += centerX - position.x;
    panY += centerY - position.y;
    zoom = Math.max(zoom, 2.5);
    zoomSlider.value = zoom;
    zoomValue.textContent = `${zoom.toFixed(2)}×`;
    drawScene();
}

function openMagnify() {
    const item = metadata[selectedName];
    magnifyTitle.textContent = selectedName;
    magnifySubtitle.textContent = item[0];
    magnifyDescription.textContent = item[7];
    magnifiedObject.className = `magnified-object ${item[8]}`;
    magnifyDialog.hidden = false;
}

function resetView() {
    zoom = 1;
    panX = 0;
    panY = 0;
    zoomSlider.value = "1";
    zoomValue.textContent = "1.00×";
    drawScene();
}

function updateAnimation(timestamp) {
    const deltaSeconds = Math.min((timestamp - lastAnimationFrame) / 1000, .2);
    lastAnimationFrame = timestamp;

    if (playing) {
        selectedDate = new Date(
            selectedDate.getTime() + deltaSeconds * animationRateDaysPerSecond * 86400000
        );

        if (timestamp - lastPositionFetch > 280) {
            lastPositionFetch = timestamp;
            loadPositions(selectedDate, true);
        }
    }

    requestAnimationFrame(updateAnimation);
}

loadPositionsButton.addEventListener("click", () => {
    const date = new Date(dateTimeControl.value);
    if (Number.isNaN(date.getTime())) {
        statusMessage.textContent = "Please select a valid date and time.";
        return;
    }
    selectedDate = date;
    referenceDate = new Date(date);
    timeScrubber.value = "0";
    loadPositions(selectedDate);
});

nowButton.addEventListener("click", () => {
    selectedDate = new Date();
    referenceDate = new Date(selectedDate);
    dateTimeControl.value = toLocalInputValue(selectedDate);
    loadPositions(selectedDate);
});

playButton.addEventListener("click", () => {
    playing = !playing;
    playButton.textContent = playing ? "⏸ Pause" : "▶ Play";
});

speedSlider.addEventListener("input", () => {
    const value = Number(speedSlider.value);
    animationRateDaysPerSecond = Math.sign(value) * Math.pow(10, Math.abs(value) / 2 - .5);
    if (value === 0) animationRateDaysPerSecond = 0;

    const absRate = Math.abs(animationRateDaysPerSecond);
    const direction = animationRateDaysPerSecond < 0 ? " backwards" : "";
    speedValue.textContent =
        absRate < 1
            ? `${(absRate * 24).toFixed(1)} hours/sec${direction}`
            : `${absRate.toFixed(1)} days/sec${direction}`;
});

zoomSlider.addEventListener("input", () => {
    zoom = Number(zoomSlider.value);
    zoomValue.textContent = `${zoom.toFixed(2)}×`;
    drawScene();
});

timeScrubber.addEventListener("input", () => {
    const offsetDays = Number(timeScrubber.value);
    selectedDate = new Date(referenceDate.getTime() + offsetDays * 86400000);
    scrubberValue.textContent =
        offsetDays === 0 ? "Reference date" : `${offsetDays > 0 ? "+" : ""}${offsetDays} days`;
    dateTimeControl.value = toLocalInputValue(selectedDate);
});

timeScrubber.addEventListener("change", () => loadPositions(selectedDate));

objectPicker.addEventListener("change", () => selectObject(objectPicker.value));
focusButton.addEventListener("click", focusSelected);
magnifyButton.addEventListener("click", openMagnify);
closeMagnifyButton.addEventListener("click", () => magnifyDialog.hidden = true);
magnifyDialog.querySelector(".magnify-backdrop").addEventListener("click", () => magnifyDialog.hidden = true);
resetViewButton.addEventListener("click", resetView);

canvas.addEventListener("wheel", event => {
    event.preventDefault();
    zoom = Math.min(8, Math.max(.55, zoom * (event.deltaY < 0 ? 1.12 : .89)));
    zoomSlider.value = zoom;
    zoomValue.textContent = `${zoom.toFixed(2)}×`;
    drawScene();
}, { passive: false });

canvas.addEventListener("mousedown", event => {
    dragging = true;
    canvas.classList.add("dragging");
    dragStartX = event.clientX;
    dragStartY = event.clientY;
    startPanX = panX;
    startPanY = panY;
});

window.addEventListener("mousemove", event => {
    if (!dragging) return;
    panX = startPanX + event.clientX - dragStartX;
    panY = startPanY + event.clientY - dragStartY;
    drawScene();
});

window.addEventListener("mouseup", () => {
    dragging = false;
    canvas.classList.remove("dragging");
});

canvas.addEventListener("click", event => {
    if (Math.hypot(event.clientX - dragStartX, event.clientY - dragStartY) > 5) return;

    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    const hit = bodies
        .map(body => ({ body, distance: Math.hypot(x - body.renderedX, y - body.renderedY) }))
        .filter(entry => entry.distance <= entry.body.renderedRadius + 9)
        .sort((a, b) => a.distance - b.distance)[0];

    if (hit) selectObject(hit.body.name);
});

canvas.addEventListener("dblclick", event => {
    const rect = canvas.getBoundingClientRect();
    const x = event.clientX - rect.left;
    const y = event.clientY - rect.top;

    const hit = bodies
        .map(body => ({ body, distance: Math.hypot(x - body.renderedX, y - body.renderedY) }))
        .filter(entry => entry.distance <= entry.body.renderedRadius + 12)
        .sort((a, b) => a.distance - b.distance)[0];

    if (hit) {
        selectObject(hit.body.name);
        openMagnify();
    }
});

window.addEventListener("resize", resizeCanvas);

selectedDate = new Date();
referenceDate = new Date(selectedDate);
dateTimeControl.value = toLocalInputValue(selectedDate);
populateObjectPicker();
resizeCanvas();
loadPositions(selectedDate);
requestAnimationFrame(updateAnimation);
