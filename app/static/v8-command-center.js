import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const state = {
    referenceDate: new Date(),
    selectedDate: new Date(),
    latitude: 12.9716,
    longitude: 77.5946,
    dashboardData: null,
    playingSolar: false,
    playingMoon: false,
    playingSky: false,
    previousFrame: performance.now(),
    previousDataRefresh: 0,
};

const bodyMetadata = {
    Sun: { color: 0xffb83d, radius: 5.8 },
    Mercury: { color: 0x9c928b, radius: 1.2 },
    Venus: { color: 0xd7a35a, radius: 1.8 },
    Earth: { color: 0x2e82e9, radius: 1.9 },
    Mars: { color: 0xc95334, radius: 1.55 },
    Jupiter: { color: 0xd7a26d, radius: 4.3 },
    Saturn: { color: 0xe2c88c, radius: 3.9 },
    Uranus: { color: 0x6ecad4, radius: 2.8 },
    Neptune: { color: 0x315ed2, radius: 2.75 },
};

const constellationSegments = [
    ["Betelgeuse", "Rigel"],
    ["Betelgeuse", "Aldebaran"],
    ["Sirius", "Procyon"],
    ["Vega", "Deneb"],
    ["Deneb", "Altair"],
    ["Altair", "Vega"],
];

function toLocalInputValue(date) {
    const offset = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function directionForAzimuth(value) {
    const names = [
        "N", "NE", "E", "SE", "S", "SW", "W", "NW",
    ];
    return names[Math.round(value / 45) % 8];
}

function dateAtOffset(days = 0, hours = 0) {
    return new Date(
        state.referenceDate.getTime() +
        days * 86400000 +
        hours * 3600000,
    );
}

async function readJson(response) {
    const contentType = response.headers.get("content-type") || "";

    if (!response.ok) {
        if (contentType.includes("application/json")) {
            const error = await response.json();
            throw new Error(error.detail || "Request failed.");
        }
        throw new Error(await response.text());
    }

    return response.json();
}

async function loadDashboardData(date = state.selectedDate) {
    const query = new URLSearchParams({
        datetime: date.toISOString(),
        latitude: String(state.latitude),
        longitude: String(state.longitude),
    });

    const response = await fetch(`/dashboard-data?${query.toString()}`);
    const data = await readJson(response);

    state.selectedDate = new Date(data.observation_time_utc);
    state.dashboardData = data;

    updateSolarData(data.solar_system);
    updateMoonData(data.moon);
    updateSkyData(data.local_sky);
    updateTrackedObjects(data.tracked_objects);

    document.getElementById("lastUpdated").textContent =
        `Updated ${new Date().toLocaleTimeString()}`;
}

async function loadAsteroids() {
    const start = state.selectedDate.toISOString().slice(0, 10);
    const endDate = new Date(state.selectedDate);
    endDate.setDate(endDate.getDate() + 6);

    const query = new URLSearchParams({
        start_date: start,
        end_date: endDate.toISOString().slice(0, 10),
    });

    const body = document.getElementById("asteroidTableBody");

    try {
        const response = await fetch(
            `/asteroids/close-approaches?${query.toString()}`,
        );
        const data = await readJson(response);

        body.innerHTML = data.objects.slice(0, 14).map((item) => {
            const size = item.estimated_diameter_meters;
            return `
                <tr>
                    <td>${item.name}</td>
                    <td>${Number(item.miss_distance_km).toLocaleString()} km</td>
                    <td>${Number(item.relative_velocity_km_per_second).toFixed(2)} km/s</td>
                    <td>${Number(size.minimum).toFixed(0)}–${Number(size.maximum).toFixed(0)} m</td>
                    <td>${item.potentially_hazardous ? "Yes" : "No"}</td>
                </tr>
            `;
        }).join("") || '<tr><td colspan="5">No objects found.</td></tr>';
    } catch (error) {
        body.innerHTML =
            `<tr><td colspan="5">${error.message}</td></tr>`;
    }
}

// ------------------------------------------------------------------
// 3D Solar System
// ------------------------------------------------------------------

const solarContainer = document.getElementById("dashboardSolarScene");
const solarScene = new THREE.Scene();
solarScene.background = new THREE.Color(0x01040b);

const solarCamera = new THREE.PerspectiveCamera(
    45,
    solarContainer.clientWidth / solarContainer.clientHeight,
    0.1,
    3000,
);
solarCamera.position.set(0, 70, 105);

const solarRenderer = new THREE.WebGLRenderer({
    antialias: true,
    alpha: false,
});
solarRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
solarRenderer.setSize(
    solarContainer.clientWidth,
    solarContainer.clientHeight,
);
solarContainer.appendChild(solarRenderer.domElement);

const solarControls = new OrbitControls(
    solarCamera,
    solarRenderer.domElement,
);
solarControls.enableDamping = true;
solarControls.minDistance = 25;
solarControls.maxDistance = 260;

solarScene.add(new THREE.AmbientLight(0x4e5f82, 0.78));

const solarLight = new THREE.PointLight(0xffffff, 4.5, 900);
solarScene.add(solarLight);

const solarBodies = new THREE.Group();
const solarOrbits = new THREE.Group();
const solarObjects = new THREE.Group();
solarScene.add(solarBodies, solarOrbits, solarObjects);

let solarMeshes = [];

function createStarField(scene, count, radius) {
    const geometry = new THREE.BufferGeometry();
    const points = [];

    for (let index = 0; index < count; index += 1) {
        const r = radius * (0.55 + Math.random() * 0.45);
        const theta = Math.random() * Math.PI * 2;
        const phi = Math.acos(2 * Math.random() - 1);

        points.push(
            r * Math.sin(phi) * Math.cos(theta),
            r * Math.cos(phi),
            r * Math.sin(phi) * Math.sin(theta),
        );
    }

    geometry.setAttribute(
        "position",
        new THREE.Float32BufferAttribute(points, 3),
    );

    scene.add(
        new THREE.Points(
            geometry,
            new THREE.PointsMaterial({
                color: 0xffffff,
                size: 0.6,
                sizeAttenuation: true,
            }),
        ),
    );
}

createStarField(solarScene, 2200, 850);

function clearGroup(group) {
    while (group.children.length) {
        const child = group.children.pop();
        child.geometry?.dispose();
        child.material?.dispose();
    }
}

function orbitRadius(distanceAu) {
    return 8 + Math.log10(1 + Math.max(distanceAu, 0)) * 32;
}

function createLabel(text) {
    const canvas = document.createElement("canvas");
    canvas.width = 192;
    canvas.height = 48;

    const context = canvas.getContext("2d");
    context.fillStyle = "rgba(5, 12, 27, .82)";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = "#f6f8ff";
    context.font = "22px system-ui";
    context.textAlign = "center";
    context.fillText(text, canvas.width / 2, 32);

    const sprite = new THREE.Sprite(
        new THREE.SpriteMaterial({
            map: new THREE.CanvasTexture(canvas),
            transparent: true,
        }),
    );
    sprite.scale.set(8.2, 2.05, 1);
    return sprite;
}

function addOrbit(distanceAu) {
    const radius = orbitRadius(distanceAu);
    const points = [];

    for (let index = 0; index <= 160; index += 1) {
        const angle = index / 160 * Math.PI * 2;
        points.push(
            new THREE.Vector3(
                Math.cos(angle) * radius,
                0,
                Math.sin(angle) * radius,
            ),
        );
    }

    solarOrbits.add(
        new THREE.LineLoop(
            new THREE.BufferGeometry().setFromPoints(points),
            new THREE.LineBasicMaterial({
                color: 0x30456d,
                transparent: true,
                opacity: 0.62,
            }),
        ),
    );
}

function addAsteroidBelt() {
    const geometry = new THREE.BufferGeometry();
    const positions = [];

    for (let index = 0; index < 1600; index += 1) {
        const angle = Math.random() * Math.PI * 2;
        const radius = 39 + Math.random() * 5.5;
        positions.push(
            Math.cos(angle) * radius,
            (Math.random() - 0.5) * 1.4,
            Math.sin(angle) * radius,
        );
    }

    geometry.setAttribute(
        "position",
        new THREE.Float32BufferAttribute(positions, 3),
    );

    solarObjects.add(
        new THREE.Points(
            geometry,
            new THREE.PointsMaterial({
                color: 0x8c7455,
                size: 0.22,
            }),
        ),
    );
}

function addTrackedMarker(name, radius, angle, color, comet = false) {
    const group = new THREE.Group();

    const mesh = new THREE.Mesh(
        comet
            ? new THREE.ConeGeometry(0.65, 3.2, 16)
            : new THREE.BoxGeometry(1.1, 0.55, 0.55),
        new THREE.MeshBasicMaterial({ color }),
    );

    if (comet) {
        mesh.rotation.z = Math.PI / 2;
    }

    group.add(mesh);
    group.position.set(
        Math.cos(angle) * radius,
        1.2,
        Math.sin(angle) * radius,
    );

    const label = createLabel(name);
    label.position.y = 2.4;
    group.add(label);
    solarObjects.add(group);
}

function rebuildSolarSystem(data) {
    clearGroup(solarBodies);
    clearGroup(solarOrbits);
    clearGroup(solarObjects);
    solarMeshes = [];

    const positions = data.positions.filter(
        (item) => item.name !== "Moon",
    );

    for (const body of positions) {
        const meta = bodyMetadata[body.name];
        if (!meta) continue;

        if (body.name !== "Sun") {
            addOrbit(body.distance_au);
        }

        const mesh = new THREE.Mesh(
            new THREE.SphereGeometry(meta.radius, 42, 42),
            body.name === "Sun"
                ? new THREE.MeshBasicMaterial({ color: meta.color })
                : new THREE.MeshStandardMaterial({
                    color: meta.color,
                    roughness: .7,
                    metalness: .02,
                }),
        );

        if (body.name !== "Sun") {
            const angle = Math.atan2(body.y_au, body.x_au);
            const radius = orbitRadius(body.distance_au);
            mesh.position.set(
                Math.cos(angle) * radius,
                body.z_au * 2.8,
                Math.sin(angle) * radius,
            );
        }

        if (body.name === "Saturn") {
            const ring = new THREE.Mesh(
                new THREE.RingGeometry(5.0, 7.1, 80),
                new THREE.MeshBasicMaterial({
                    color: 0xbda477,
                    side: THREE.DoubleSide,
                    transparent: true,
                    opacity: .82,
                }),
            );
            ring.rotation.x = Math.PI / 2;
            mesh.add(ring);
        }

        const label = createLabel(body.name);
        label.position.y = meta.radius + 2.2;
        label.userData.isLabel = true;
        mesh.add(label);

        mesh.userData.body = body;
        solarBodies.add(mesh);
        solarMeshes.push(mesh);
    }

    addAsteroidBelt();
    addTrackedMarker("ISS", 18.4, 0.32, 0xe9efff);
    addTrackedMarker("Voyager 1", 104, 5.45, 0xe9efff);
    addTrackedMarker("Comet C/2023 A3", 78, 4.68, 0xc9e8ff, true);

    updateSolarVisibility();
}

function updateSolarVisibility() {
    solarOrbits.visible =
        document.getElementById("toggleOrbits").checked;

    const labelsVisible =
        document.getElementById("toggleLabels").checked;

    solarMeshes.forEach((mesh) => {
        mesh.children.forEach((child) => {
            if (child.userData.isLabel) {
                child.visible = labelsVisible;
            }
        });
    });

    solarObjects.visible =
        document.getElementById("toggleObjects").checked;
}

function updateSolarData(data) {
    rebuildSolarSystem(data);

    const selectedNames = ["Sun", "Earth", "Jupiter", "Saturn"];
    const cards = selectedNames.map((name) => {
        const body = data.positions.find((item) => item.name === name);
        const meta = bodyMetadata[name];

        return `
            <article class="data-card">
                <span>${name.toUpperCase()}</span>
                <div><em>Distance</em><strong>${body ? Number(body.distance_au).toFixed(2) : "—"} AU</strong></div>
                <div><em>Radius</em><strong>${meta ? meta.radius.toFixed(1) : "—"} visual</strong></div>
            </article>
        `;
    });

    document.getElementById("planetSummary").innerHTML =
        cards.join("");
}

const solarRaycaster = new THREE.Raycaster();
const solarPointer = new THREE.Vector2();

solarRenderer.domElement.addEventListener("click", (event) => {
    const rect = solarRenderer.domElement.getBoundingClientRect();

    solarPointer.x =
        ((event.clientX - rect.left) / rect.width) * 2 - 1;
    solarPointer.y =
        -((event.clientY - rect.top) / rect.height) * 2 + 1;

    solarRaycaster.setFromCamera(solarPointer, solarCamera);
    const hits = solarRaycaster.intersectObjects(solarMeshes);

    if (!hits.length) return;

    const mesh = hits[0].object;
    const root = mesh.userData.body
        ? mesh
        : hits[0].object.parent;
    const body = root.userData.body;

    if (!body) return;

    solarControls.target.copy(root.position);
});

document.getElementById("toggleOrbits")
    .addEventListener("change", updateSolarVisibility);
document.getElementById("toggleLabels")
    .addEventListener("change", updateSolarVisibility);
document.getElementById("toggleObjects")
    .addEventListener("change", updateSolarVisibility);

// ------------------------------------------------------------------
// 3D Moon
// ------------------------------------------------------------------

const moonContainer = document.getElementById("dashboardMoonScene");
const moonScene = new THREE.Scene();
moonScene.background = new THREE.Color(0x01040b);

const moonCamera = new THREE.PerspectiveCamera(
    42,
    moonContainer.clientWidth / moonContainer.clientHeight,
    0.1,
    1000,
);
moonCamera.position.set(0, .6, 8.5);

const moonRenderer = new THREE.WebGLRenderer({ antialias: true });
moonRenderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
moonRenderer.setSize(
    moonContainer.clientWidth,
    moonContainer.clientHeight,
);
moonContainer.appendChild(moonRenderer.domElement);

const moonControls = new OrbitControls(
    moonCamera,
    moonRenderer.domElement,
);
moonControls.enableDamping = true;
moonControls.minDistance = 4.2;
moonControls.maxDistance = 18;

moonScene.add(new THREE.AmbientLight(0x202635, .38));

const moonMaterial = new THREE.MeshStandardMaterial({
    color: 0xb5b5b2,
    roughness: .98,
    metalness: 0,
});

const moonMesh = new THREE.Mesh(
    new THREE.SphereGeometry(2.75, 96, 96),
    moonMaterial,
);
moonScene.add(moonMesh);

const moonPhaseLight = new THREE.DirectionalLight(
    0xffffff,
    4.2,
);
moonScene.add(moonPhaseLight);

const moonRimLight = new THREE.DirectionalLight(
    0x5f8de8,
    .48,
);
moonRimLight.position.set(-5, 3, -6);
moonScene.add(moonRimLight);

const craterMaterial = new THREE.MeshStandardMaterial({
    color: 0x777875,
    roughness: 1,
});

[
    [-.9, .7, 2.55, .34],
    [.75, .85, 2.55, .27],
    [.35, -.65, 2.62, .33],
    [-.55, -.55, 2.62, .22],
    [1.2, -.15, 2.42, .2],
    [-1.35, .05, 2.36, .18],
].forEach(([x, y, z, radius]) => {
    const crater = new THREE.Mesh(
        new THREE.SphereGeometry(radius, 24, 24),
        craterMaterial,
    );
    crater.position.set(x, y, z);
    moonMesh.add(crater);
});

createStarField(moonScene, 900, 500);

function updateMoonData(data) {
    document.getElementById("moonPhase").textContent =
        data.phase_name;
    document.getElementById("moonIllumination").textContent =
        `${Number(data.illumination_percent).toFixed(1)}%`;
    document.getElementById("moonDistance").textContent =
        `${Number(data.distance_from_earth_km).toLocaleString()} km`;
    document.getElementById("moonRa").textContent =
        `${Number(data.right_ascension_degrees).toFixed(3)}°`;
    document.getElementById("moonDec").textContent =
        `${Number(data.declination_degrees).toFixed(3)}°`;
    document.getElementById("moonWaxing").textContent =
        data.waxing ? "Yes" : "No";
    document.getElementById("moonElongation").textContent =
        `${Number(data.sun_moon_elongation_degrees).toFixed(2)}°`;

    const phase = Number(data.illuminated_fraction);
    const side = data.waxing ? 1 : -1;
    const lightAngle = (1 - phase) * Math.PI;

    moonPhaseLight.position.set(
        Math.cos(lightAngle) * 7 * side,
        .3,
        Math.sin(lightAngle) * 7,
    );
}

// ------------------------------------------------------------------
// Local sky
// ------------------------------------------------------------------

const skyCanvas = document.getElementById("dashboardSkyCanvas");
const skyContext = skyCanvas.getContext("2d");
let localSkyObjects = [];

function resizeSkyCanvas() {
    const rect = skyCanvas.getBoundingClientRect();
    const dpr = window.devicePixelRatio || 1;
    skyCanvas.width = Math.floor(rect.width * dpr);
    skyCanvas.height = Math.floor(rect.height * dpr);
    skyContext.setTransform(dpr, 0, 0, dpr, 0, 0);
    drawLocalSky();
}

function projectSkyObject(item) {
    const rect = skyCanvas.getBoundingClientRect();
    const cx = rect.width / 2;
    const cy = rect.height * .53;
    const radius = Math.min(rect.width, rect.height) * .43;
    const radial =
        ((90 - item.altitude_degrees) / 90) * radius;
    const angle =
        item.azimuth_degrees * Math.PI / 180;

    return {
        x: cx + Math.sin(angle) * radial,
        y: cy - Math.cos(angle) * radial,
        radius,
        cx,
        cy,
    };
}

function drawLocalSky() {
    const rect = skyCanvas.getBoundingClientRect();
    skyContext.clearRect(0, 0, rect.width, rect.height);

    const cx = rect.width / 2;
    const cy = rect.height * .53;
    const radius = Math.min(rect.width, rect.height) * .43;

    const gradient = skyContext.createRadialGradient(
        cx, cy, 0,
        cx, cy, radius,
    );
    gradient.addColorStop(0, "#162654");
    gradient.addColorStop(.6, "#0a1531");
    gradient.addColorStop(1, "#02050d");

    skyContext.fillStyle = "#01040b";
    skyContext.fillRect(0, 0, rect.width, rect.height);

    skyContext.beginPath();
    skyContext.arc(cx, cy, radius, 0, Math.PI * 2);
    skyContext.fillStyle = gradient;
    skyContext.fill();

    for (const altitude of [0, 30, 60]) {
        const r = ((90 - altitude) / 90) * radius;
        skyContext.beginPath();
        skyContext.arc(cx, cy, r, 0, Math.PI * 2);
        skyContext.strokeStyle = "rgba(112,146,211,.18)";
        skyContext.stroke();
    }

    const labels = [
        [0, "N"], [90, "E"], [180, "S"], [270, "W"],
    ];

    skyContext.fillStyle = "#a8c6ff";
    skyContext.font = "bold 11px system-ui";
    skyContext.textAlign = "center";

    for (const [azimuth, label] of labels) {
        const angle = azimuth * Math.PI / 180;
        skyContext.fillText(
            label,
            cx + Math.sin(angle) * (radius + 13),
            cy - Math.cos(angle) * (radius + 13) + 4,
        );
    }

    if (document.getElementById("toggleConstellations").checked) {
        const map = new Map(
            localSkyObjects.map((item) => [item.name, item]),
        );

        skyContext.save();
        skyContext.setLineDash([4, 4]);
        skyContext.strokeStyle = "rgba(71,111,255,.62)";

        for (const [fromName, toName] of constellationSegments) {
            const from = map.get(fromName);
            const to = map.get(toName);
            if (!from || !to) continue;

            const a = projectSkyObject(from);
            const b = projectSkyObject(to);

            skyContext.beginPath();
            skyContext.moveTo(a.x, a.y);
            skyContext.lineTo(b.x, b.y);
            skyContext.stroke();
        }
        skyContext.restore();
    }

    for (const item of localSkyObjects) {
        const point = projectSkyObject(item);

        const radiusValue =
            item.category === "moon"
                ? 6
                : item.category === "planet"
                    ? 4.2
                    : 2.4;

        skyContext.beginPath();
        skyContext.fillStyle =
            item.category === "moon"
                ? "#e8e7df"
                : item.category === "planet"
                    ? "#e9ad60"
                    : "#d9e7ff";

        skyContext.shadowBlur = 12;
        skyContext.shadowColor = skyContext.fillStyle;
        skyContext.arc(
            point.x,
            point.y,
            radiusValue,
            0,
            Math.PI * 2,
        );
        skyContext.fill();
        skyContext.shadowBlur = 0;

        if (document.getElementById("toggleSkyLabels").checked) {
            skyContext.fillStyle = "#eef3ff";
            skyContext.font = "9px system-ui";
            skyContext.textAlign = "left";
            skyContext.fillText(
                item.name,
                point.x + radiusValue + 4,
                point.y - 3,
            );
        }
    }
}

function updateSkyData(data) {
    const minAltitude =
        Number(document.getElementById("skyMinAltitude").value);

    localSkyObjects = data.objects.filter(
        (item) => item.altitude_degrees >= minAltitude,
    );

    document.getElementById("visibleObjectCount").textContent =
        localSkyObjects.length;
    document.getElementById("visiblePlanetCount").textContent =
        localSkyObjects.filter((item) => item.category === "planet").length;
    document.getElementById("visibleStarCount").textContent =
        localSkyObjects.filter((item) => item.category === "star").length;
    document.getElementById("visibleMoonValue").textContent =
        localSkyObjects.some((item) => item.category === "moon")
            ? "Yes"
            : "No";

    drawLocalSky();
}

// ------------------------------------------------------------------
// Human-made objects
// ------------------------------------------------------------------

function updateTrackedObjects(data) {
    const cards = data.objects
        .filter((item) =>
            ["space_station", "space_telescope", "deep_space_probe"]
                .includes(item.category)
        )
        .map((item) => `
            <article class="tracked-object-card">
                <div class="object-icon"></div>
                <div>
                    <strong>${item.name}</strong>
                    <span>${item.status}</span>
                    <span>
                        ${item.altitude_km ? `Altitude ${item.altitude_km} km` : "Deep-space marker"}
                        ${item.velocity_km_per_second ? ` · ${item.velocity_km_per_second} km/s` : ""}
                    </span>
                </div>
            </article>
        `);

    document.getElementById("satelliteCards").innerHTML =
        cards.join("");
}

// ------------------------------------------------------------------
// Controls
// ------------------------------------------------------------------

document.getElementById("globalDateTime").value =
    toLocalInputValue(state.referenceDate);

document.getElementById("locationPreset")
    .addEventListener("change", (event) => {
        const [lat, lon] = event.target.value.split(",").map(Number);
        state.latitude = lat;
        state.longitude = lon;
        document.getElementById("skyLocationLabel").textContent =
            event.target.options[event.target.selectedIndex].text;
        loadDashboardData(state.selectedDate);
    });

document.getElementById("refreshDashboard")
    .addEventListener("click", () => {
        state.referenceDate =
            new Date(document.getElementById("globalDateTime").value);
        state.selectedDate =
            new Date(state.referenceDate);
        loadDashboardData(state.selectedDate);
        loadAsteroids();
    });

document.getElementById("nowButton")
    .addEventListener("click", () => {
        state.referenceDate = new Date();
        state.selectedDate = new Date();
        document.getElementById("globalDateTime").value =
            toLocalInputValue(state.referenceDate);
        loadDashboardData(state.selectedDate);
        loadAsteroids();
    });

document.getElementById("timeMachineButton")
    .addEventListener("click", () => {
        document.getElementById("globalDateTime").focus();
    });

document.getElementById("solarPlayPause")
    .addEventListener("click", (event) => {
        state.playingSolar = !state.playingSolar;
        event.target.textContent =
            state.playingSolar ? "⏸" : "▶";
    });

document.getElementById("moonPlayPause")
    .addEventListener("click", (event) => {
        state.playingMoon = !state.playingMoon;
        event.target.textContent =
            state.playingMoon ? "⏸" : "▶";
    });

document.getElementById("skyPlayPause")
    .addEventListener("click", (event) => {
        state.playingSky = !state.playingSky;
        event.target.textContent =
            state.playingSky ? "⏸" : "▶";
    });

document.getElementById("solarTimeline")
    .addEventListener("change", (event) => {
        const days = Number(event.target.value);
        state.selectedDate = dateAtOffset(days, 0);
        document.getElementById("solarTimeLabel").textContent =
            `${days >= 0 ? "+" : ""}${days} days`;
        loadDashboardData(state.selectedDate);
    });

document.getElementById("moonTimeline")
    .addEventListener("change", (event) => {
        const days = Number(event.target.value);
        state.selectedDate = dateAtOffset(days, 0);
        document.getElementById("moonTimeLabel").textContent =
            `${days >= 0 ? "+" : ""}${days} days`;
        loadDashboardData(state.selectedDate);
    });

document.getElementById("skyTimeline")
    .addEventListener("change", (event) => {
        const hours = Number(event.target.value);
        state.selectedDate = dateAtOffset(0, hours);
        document.getElementById("skyTimeLabel").textContent =
            `${hours >= 0 ? "+" : ""}${hours} hours`;
        loadDashboardData(state.selectedDate);
    });

[
    ["solarStepBack", -1, 0],
    ["solarStepForward", 1, 0],
    ["moonStepBack", -1, 0],
    ["moonStepForward", 1, 0],
    ["skyStepBack", 0, -1],
    ["skyStepForward", 0, 1],
].forEach(([id, days, hours]) => {
    document.getElementById(id).addEventListener("click", () => {
        state.selectedDate = new Date(
            state.selectedDate.getTime() +
            days * 86400000 +
            hours * 3600000,
        );
        loadDashboardData(state.selectedDate);
    });
});

document.getElementById("skyMinAltitude")
    .addEventListener("input", () => {
        if (state.dashboardData) {
            updateSkyData(state.dashboardData.local_sky);
        }
    });

document.getElementById("toggleConstellations")
    .addEventListener("change", drawLocalSky);
document.getElementById("toggleSkyLabels")
    .addEventListener("change", drawLocalSky);

document.querySelectorAll(".object-tabs button").forEach((button) => {
    button.addEventListener("click", () => {
        document.querySelectorAll(".object-tabs button")
            .forEach((item) => item.classList.remove("active"));
        document.querySelectorAll(".object-tab")
            .forEach((item) => item.classList.remove("active"));

        button.classList.add("active");

        const mapping = {
            asteroids: "asteroidTab",
            comets: "cometsTab",
            satellites: "satellitesTab",
        };

        document.getElementById(mapping[button.dataset.tab])
            .classList.add("active");
    });
});

// ------------------------------------------------------------------
// Animation loop
// ------------------------------------------------------------------

function animate(time) {
    const delta =
        Math.min((time - state.previousFrame) / 1000, .18);
    state.previousFrame = time;

    solarMeshes.forEach((mesh) => {
        mesh.rotation.y += delta * .16;
    });
    moonMesh.rotation.y += delta * .035;

    let changed = false;

    if (state.playingSolar) {
        const speed =
            Number(document.getElementById("solarPlaybackSpeed").value);
        state.selectedDate = new Date(
            state.selectedDate.getTime() +
            delta * speed * 86400000,
        );
        changed = true;
    }

    if (state.playingMoon) {
        state.selectedDate = new Date(
            state.selectedDate.getTime() +
            delta * .75 * 86400000,
        );
        changed = true;
    }

    if (state.playingSky) {
        state.selectedDate = new Date(
            state.selectedDate.getTime() +
            delta * .5 * 3600000,
        );
        changed = true;
    }

    if (changed && time - state.previousDataRefresh > 500) {
        state.previousDataRefresh = time;
        loadDashboardData(state.selectedDate);
    }

    solarControls.update();
    moonControls.update();

    solarRenderer.render(solarScene, solarCamera);
    moonRenderer.render(moonScene, moonCamera);

    requestAnimationFrame(animate);
}

window.addEventListener("resize", () => {
    solarCamera.aspect =
        solarContainer.clientWidth / solarContainer.clientHeight;
    solarCamera.updateProjectionMatrix();
    solarRenderer.setSize(
        solarContainer.clientWidth,
        solarContainer.clientHeight,
    );

    moonCamera.aspect =
        moonContainer.clientWidth / moonContainer.clientHeight;
    moonCamera.updateProjectionMatrix();
    moonRenderer.setSize(
        moonContainer.clientWidth,
        moonContainer.clientHeight,
    );

    resizeSkyCanvas();
});

resizeSkyCanvas();
loadDashboardData(state.selectedDate);
loadAsteroids();
requestAnimationFrame(animate);
