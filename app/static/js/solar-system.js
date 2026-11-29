import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("solarScene");
const dateInput = document.getElementById("solarDate");
const loadButton = document.getElementById("solarLoad");
const playButton = document.getElementById("solarPlay");
const speedInput = document.getElementById("solarSpeed");
const scaleInput = document.getElementById("solarScale");

const scene = new THREE.Scene();
scene.background = null; // transparent: the page's starfield shows through

const camera = new THREE.PerspectiveCamera(
    50,
    container.clientWidth / container.clientHeight,
    0.1,
    5000,
);
camera.position.set(0, 115, 185);

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(container.clientWidth, container.clientHeight);
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.minDistance = 25;
controls.maxDistance = 850;

scene.add(new THREE.AmbientLight(0x8a80c0, 1.25));

const sunLight = new THREE.PointLight(0xffffff, 4.5, 1500);
scene.add(sunLight);

const starGeometry = new THREE.BufferGeometry();
const starPositions = [];
for (let index = 0; index < 2400; index += 1) {
    const radius = 650 + Math.random() * 1300;
    const theta = Math.random() * Math.PI * 2;
    const phi = Math.acos(2 * Math.random() - 1);
    starPositions.push(
        radius * Math.sin(phi) * Math.cos(theta),
        radius * Math.cos(phi),
        radius * Math.sin(phi) * Math.sin(theta),
    );
}
starGeometry.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(starPositions, 3),
);
const stars = new THREE.Points(
    starGeometry,
    new THREE.PointsMaterial({
        color: 0xffffff,
        size: 1.25,
        sizeAttenuation: true,
    }),
);
scene.add(stars);

const metadata = {
    Sun: { color: 0xffb83d, radius: 7 },
    Mercury: { color: 0xa69d96, radius: 1.1 },
    Venus: { color: 0xd6a15a, radius: 1.7 },
    Earth: { color: 0x3c82e8, radius: 1.8 },
    Mars: { color: 0xc94f32, radius: 1.45 },
    Jupiter: { color: 0xd2a170, radius: 4.2 },
    Saturn: { color: 0xe1c58a, radius: 3.7 },
    Uranus: { color: 0x76ced4, radius: 2.8 },
    Neptune: { color: 0x3d65d5, radius: 2.7 },
    Moon: { color: 0xc8c9cc, radius: 0.7 },
};

const bodyGroup = new THREE.Group();
scene.add(bodyGroup);

const orbitGroup = new THREE.Group();
scene.add(orbitGroup);

let bodyMeshes = [];
let selectedDate = new Date();
let playing = false;
let previousTime = performance.now();
let previousFetch = 0;

function toInputValue(date) {
    const offset = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

function compressedDistance(value) {
    return Math.sqrt(Math.max(value, 0.00001) / 30.05) * 115 * Number(scaleInput.value);
}

function clearGroup(group) {
    while (group.children.length) {
        const child = group.children.pop();
        child.geometry?.dispose();
        child.material?.dispose();
    }
}

function createOrbit(distanceAu) {
    const curve = new THREE.EllipseCurve(
        0,
        0,
        compressedDistance(distanceAu),
        compressedDistance(distanceAu),
        0,
        Math.PI * 2,
        false,
        0,
    );

    const points = curve
        .getPoints(180)
        .map((point) => new THREE.Vector3(point.x, 0, point.y));

    const geometry = new THREE.BufferGeometry().setFromPoints(points);
    const material = new THREE.LineBasicMaterial({
        color: 0x4b3d8c,
        transparent: true,
        opacity: 0.55,
    });
    orbitGroup.add(new THREE.LineLoop(geometry, material));
}

function createLabel(name) {
    const canvas = document.createElement("canvas");
    canvas.width = 256;
    canvas.height = 64;
    const context = canvas.getContext("2d");
    context.fillStyle = "rgba(5,9,20,.72)";
    context.fillRect(0, 0, canvas.width, canvas.height);
    context.fillStyle = "#f6f8ff";
    context.font = "28px system-ui";
    context.textAlign = "center";
    context.fillText(name, 128, 42);

    const texture = new THREE.CanvasTexture(canvas);
    const material = new THREE.SpriteMaterial({
        map: texture,
        transparent: true,
    });
    const sprite = new THREE.Sprite(material);
    sprite.scale.set(11, 2.75, 1);
    return sprite;
}

function renderPositions(data) {
    clearGroup(bodyGroup);
    clearGroup(orbitGroup);
    bodyMeshes = [];

    const planets = data.positions.filter(
        (item) => item.name !== "Sun" && item.name !== "Moon",
    );
    planets.forEach((planet) => createOrbit(planet.distance_au));

    for (const body of data.positions) {
        if (body.name === "Moon") continue;

        const meta = metadata[body.name];
        if (!meta) continue;

        const geometry = new THREE.SphereGeometry(meta.radius, 40, 40);
        const material = body.name === "Sun"
            ? new THREE.MeshBasicMaterial({ color: meta.color })
            : new THREE.MeshStandardMaterial({
                color: meta.color,
                roughness: 0.75,
                metalness: 0.05,
            });

        const mesh = new THREE.Mesh(geometry, material);

        if (body.name !== "Sun") {
            const planarDistance = Math.hypot(body.x_au, body.y_au);
            const angle = Math.atan2(body.y_au, body.x_au);
            const radius = compressedDistance(planarDistance);
            mesh.position.set(
                Math.cos(angle) * radius,
                body.z_au * 2.3,
                Math.sin(angle) * radius,
            );
        }

        mesh.userData = body;
        const label = createLabel(body.name);
        label.position.set(0, meta.radius + 2.4, 0);
        mesh.add(label);

        if (body.name === "Saturn") {
            const ring = new THREE.Mesh(
                new THREE.RingGeometry(5.0, 7.0, 64),
                new THREE.MeshBasicMaterial({
                    color: 0xbda77b,
                    side: THREE.DoubleSide,
                    transparent: true,
                    opacity: 0.7,
                }),
            );
            ring.rotation.x = Math.PI / 2;
            mesh.add(ring);
        }

        bodyGroup.add(mesh);
        bodyMeshes.push(mesh);
    }
}

async function loadPositions(date = selectedDate) {
    document.getElementById("solarStatus").textContent = "Calculating positions...";

    try {
        const response = await fetch(
            `/solar-system/positions?datetime=${encodeURIComponent(date.toISOString())}`,
        );
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load positions.");
        }

        selectedDate = new Date(data.observation_time_utc);
        dateInput.value = toInputValue(selectedDate);
        renderPositions(data);
        document.getElementById("solarStatus").textContent =
            `Showing calculated positions for ${selectedDate.toLocaleString()}`;
    } catch (error) {
        document.getElementById("solarStatus").textContent = error.message;
        playing = false;
        playButton.textContent = "▶ Play";
    }
}

const raycaster = new THREE.Raycaster();
const pointer = new THREE.Vector2();

renderer.domElement.addEventListener("click", (event) => {
    const rect = renderer.domElement.getBoundingClientRect();
    pointer.x = ((event.clientX - rect.left) / rect.width) * 2 - 1;
    pointer.y = -((event.clientY - rect.top) / rect.height) * 2 + 1;

    raycaster.setFromCamera(pointer, camera);
    const hits = raycaster.intersectObjects(bodyMeshes, false);
    if (!hits.length) return;

    const body = hits[0].object.userData;
    document.getElementById("solarObjectName").textContent = body.name;
    document.getElementById("solarDistance").textContent =
        `${Number(body.distance_au).toFixed(5)} AU`;
    document.getElementById("solarX").textContent =
        `${Number(body.x_au).toFixed(5)} AU`;
    document.getElementById("solarY").textContent =
        `${Number(body.y_au).toFixed(5)} AU`;
    document.getElementById("solarZ").textContent =
        `${Number(body.z_au).toFixed(5)} AU`;
});

loadButton.addEventListener("click", () => {
    selectedDate = new Date(dateInput.value);
    loadPositions(selectedDate);
});

playButton.addEventListener("click", () => {
    playing = !playing;
    playButton.textContent = playing ? "⏸ Pause" : "▶ Play";
});

scaleInput.addEventListener("input", () => loadPositions(selectedDate));

function animate(time) {
    const delta = Math.min((time - previousTime) / 1000, 0.2);
    previousTime = time;

    if (playing) {
        const speedValue = Number(speedInput.value);
        const daysPerSecond = speedValue === 0
            ? 0
            : Math.sign(speedValue) * Math.pow(2, Math.abs(speedValue) - 1);

        selectedDate = new Date(
            selectedDate.getTime() + delta * daysPerSecond * 86400000,
        );

        if (time - previousFetch > 300) {
            previousFetch = time;
            loadPositions(selectedDate);
        }
    }

    bodyMeshes.forEach((mesh) => {
        mesh.rotation.y += delta * 0.18;
    });

    controls.update();
    renderer.render(scene, camera);
    requestAnimationFrame(animate);
}

window.addEventListener("resize", () => {
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
});

selectedDate = new Date();
dateInput.value = toInputValue(selectedDate);
loadPositions(selectedDate);
requestAnimationFrame(animate);
