import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("moonScene");
const dateInput = document.getElementById("moonDate");
const loadButton = document.getElementById("moonLoad");
const playButton = document.getElementById("moonPlay");
const speedInput = document.getElementById("moonSpeed");

const scene = new THREE.Scene();
scene.background = new THREE.Color(0x01030a);

const camera = new THREE.PerspectiveCamera(
    45,
    container.clientWidth / container.clientHeight,
    0.1,
    1000,
);
camera.position.set(0, 0.6, 10);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(container.clientWidth, container.clientHeight);
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.minDistance = 5;
controls.maxDistance = 25;

scene.add(new THREE.AmbientLight(0x252b3a, 0.55));

const moonMaterial = new THREE.MeshStandardMaterial({
    color: 0xa6a7aa,
    roughness: 0.96,
    metalness: 0,
});

const moon = new THREE.Mesh(
    new THREE.SphereGeometry(3, 96, 96),
    moonMaterial,
);
scene.add(moon);

const craterMaterial = new THREE.MeshStandardMaterial({
    color: 0x77797e,
    roughness: 1,
});

const craters = [
    [0.8, 0.7, 2.75, 0.28],
    [-1.0, 0.55, 2.65, 0.38],
    [0.45, -0.8, 2.8, 0.32],
    [-0.7, -0.55, 2.75, 0.22],
    [1.35, -0.15, 2.6, 0.18],
];

for (const [x, y, z, radius] of craters) {
    const crater = new THREE.Mesh(
        new THREE.SphereGeometry(radius, 24, 24),
        craterMaterial,
    );
    crater.position.set(x, y, z);
    moon.add(crater);
}

const phaseLight = new THREE.DirectionalLight(0xffffff, 3.5);
phaseLight.position.set(6, 0, 6);
scene.add(phaseLight);

const rimLight = new THREE.DirectionalLight(0x6fa9ff, 0.5);
rimLight.position.set(-5, 2, -4);
scene.add(rimLight);

const starGeometry = new THREE.BufferGeometry();
const starPositions = [];
for (let index = 0; index < 1300; index += 1) {
    starPositions.push(
        (Math.random() - 0.5) * 500,
        (Math.random() - 0.5) * 500,
        (Math.random() - 0.5) * 500,
    );
}
starGeometry.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(starPositions, 3),
);
scene.add(new THREE.Points(
    starGeometry,
    new THREE.PointsMaterial({ color: 0xffffff, size: 0.38 }),
));

let selectedDate = new Date();
let playing = false;
let previous = performance.now();
let previousFetch = 0;

function toInputValue(date) {
    const offset = date.getTimezoneOffset() * 60000;
    return new Date(date.getTime() - offset).toISOString().slice(0, 16);
}

async function loadMoon(date = selectedDate) {
    document.getElementById("moonStatus").textContent = "Calculating lunar state...";

    try {
        const response = await fetch(
            `/moon?datetime=${encodeURIComponent(date.toISOString())}`,
        );
        const data = await response.json();

        if (!response.ok) {
            throw new Error(data.detail || "Unable to load Moon data.");
        }

        selectedDate = new Date(data.observation_time_utc);
        dateInput.value = toInputValue(selectedDate);

        const illumination = data.illuminated_fraction;
        const direction = data.waxing ? 1 : -1;
        const angle = (1 - illumination) * Math.PI * 0.95;

        phaseLight.position.set(
            Math.cos(angle) * 8 * direction,
            0,
            Math.sin(angle) * 8,
        );

        document.getElementById("moonPhase").textContent = data.phase_name;
        document.getElementById("moonIllumination").textContent =
            `${data.illumination_percent.toFixed(2)}%`;
        document.getElementById("moonDistance").textContent =
            `${Number(data.distance_from_earth_km).toLocaleString()} km`;
        document.getElementById("moonRa").textContent =
            `${data.right_ascension_degrees.toFixed(4)}°`;
        document.getElementById("moonDec").textContent =
            `${data.declination_degrees.toFixed(4)}°`;
        document.getElementById("moonStatus").textContent =
            `Updated for ${selectedDate.toLocaleString()}`;
    } catch (error) {
        document.getElementById("moonStatus").textContent = error.message;
        playing = false;
        playButton.textContent = "▶ Animate";
    }
}

loadButton.addEventListener("click", () => {
    selectedDate = new Date(dateInput.value);
    loadMoon(selectedDate);
});

playButton.addEventListener("click", () => {
    playing = !playing;
    playButton.textContent = playing ? "⏸ Pause" : "▶ Animate";
});

function animate(time) {
    const delta = Math.min((time - previous) / 1000, 0.2);
    previous = time;

    moon.rotation.y += delta * 0.08;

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
            loadMoon(selectedDate);
        }
    }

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
loadMoon(selectedDate);
requestAnimationFrame(animate);
