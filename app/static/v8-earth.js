import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("earthScene");
const scene = new THREE.Scene();
scene.background = new THREE.Color(0x01030a);

const camera = new THREE.PerspectiveCamera(
    45,
    container.clientWidth / container.clientHeight,
    0.1,
    1000,
);
camera.position.set(0, 1, 11);

const renderer = new THREE.WebGLRenderer({ antialias: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(container.clientWidth, container.clientHeight);
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.minDistance = 5.5;
controls.maxDistance = 28;

scene.add(new THREE.AmbientLight(0x334466, 0.65));

const sun = new THREE.DirectionalLight(0xffffff, 3.4);
sun.position.set(8, 4, 7);
scene.add(sun);

const earthMaterial = new THREE.MeshStandardMaterial({
    color: 0x2467bd,
    roughness: 0.78,
    metalness: 0.02,
});

const earth = new THREE.Mesh(
    new THREE.SphereGeometry(3, 96, 96),
    earthMaterial,
);
earth.rotation.z = THREE.MathUtils.degToRad(-23.4);
scene.add(earth);

const landMaterial = new THREE.MeshStandardMaterial({
    color: 0x4d8b55,
    roughness: 0.95,
    transparent: true,
    opacity: 0.92,
});

const landShapes = [
    [-1.2, 0.8, 0.7, 1.1],
    [0.6, 1.05, 1.0, 0.75],
    [1.2, -0.2, 0.55, 1.25],
    [-0.7, -0.85, 0.7, 1.0],
];

for (const [longitude, latitude, width, height] of landShapes) {
    const patch = new THREE.Mesh(
        new THREE.SphereGeometry(3.015, 30, 20, longitude, width, latitude, height),
        landMaterial,
    );
    patch.rotation.z = earth.rotation.z;
    scene.add(patch);
}

const gridMaterial = new THREE.LineBasicMaterial({
    color: 0x8ab8ff,
    transparent: true,
    opacity: 0.25,
});

const gridGroup = new THREE.Group();

for (let latitude = -60; latitude <= 60; latitude += 30) {
    const radius = 3 * Math.cos(THREE.MathUtils.degToRad(latitude));
    const y = 3 * Math.sin(THREE.MathUtils.degToRad(latitude));
    const points = [];
    for (let step = 0; step <= 128; step += 1) {
        const angle = (step / 128) * Math.PI * 2;
        points.push(new THREE.Vector3(
            Math.cos(angle) * radius,
            y,
            Math.sin(angle) * radius,
        ));
    }
    gridGroup.add(new THREE.LineLoop(
        new THREE.BufferGeometry().setFromPoints(points),
        gridMaterial,
    ));
}

for (let longitude = 0; longitude < 180; longitude += 30) {
    const points = [];
    for (let step = 0; step <= 128; step += 1) {
        const angle = (step / 128) * Math.PI * 2;
        points.push(new THREE.Vector3(
            Math.sin(angle) * 3 * Math.cos(THREE.MathUtils.degToRad(longitude)),
            Math.cos(angle) * 3,
            Math.sin(angle) * 3 * Math.sin(THREE.MathUtils.degToRad(longitude)),
        ));
    }
    gridGroup.add(new THREE.LineLoop(
        new THREE.BufferGeometry().setFromPoints(points),
        gridMaterial,
    ));
}
gridGroup.rotation.z = earth.rotation.z;
scene.add(gridGroup);

const atmosphere = new THREE.Mesh(
    new THREE.SphereGeometry(3.16, 64, 64),
    new THREE.MeshBasicMaterial({
        color: 0x4aa8ff,
        transparent: true,
        opacity: 0.12,
        side: THREE.BackSide,
    }),
);
atmosphere.rotation.z = earth.rotation.z;
scene.add(atmosphere);

const starGeometry = new THREE.BufferGeometry();
const positions = [];
for (let index = 0; index < 1200; index += 1) {
    positions.push(
        (Math.random() - 0.5) * 450,
        (Math.random() - 0.5) * 450,
        (Math.random() - 0.5) * 450,
    );
}
starGeometry.setAttribute(
    "position",
    new THREE.Float32BufferAttribute(positions, 3),
);
scene.add(new THREE.Points(
    starGeometry,
    new THREE.PointsMaterial({ color: 0xffffff, size: 0.35 }),
));

let paused = false;
let previous = performance.now();

document.getElementById("earthPause").addEventListener("click", () => {
    paused = !paused;
    document.getElementById("earthPause").textContent =
        paused ? "Resume" : "Pause";
});

document.getElementById("earthReset").addEventListener("click", () => {
    camera.position.set(0, 1, 11);
    controls.target.set(0, 0, 0);
});

document.getElementById("earthGrid").addEventListener("change", (event) => {
    gridGroup.visible = event.target.checked;
});

document.getElementById("earthAtmosphere").addEventListener("change", (event) => {
    atmosphere.visible = event.target.checked;
});

document.getElementById("earthNight").addEventListener("change", (event) => {
    sun.visible = event.target.checked;
    earthMaterial.emissive = new THREE.Color(
        event.target.checked ? 0x000000 : 0x123765,
    );
    earthMaterial.emissiveIntensity = event.target.checked ? 0 : 0.55;
});

function animate(time) {
    const delta = Math.min((time - previous) / 1000, 0.2);
    previous = time;

    if (!paused) {
        const speed = Number(document.getElementById("earthSpeed").value);
        earth.rotation.y += delta * 0.22 * speed;
        gridGroup.rotation.y += delta * 0.22 * speed;
        atmosphere.rotation.y += delta * 0.22 * speed;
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

requestAnimationFrame(animate);
