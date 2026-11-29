import * as THREE from "three";
import { OrbitControls } from "three/addons/controls/OrbitControls.js";

const container = document.getElementById("earthScene");
const scene = new THREE.Scene();
scene.background = null; // transparent: the page's starfield shows through

const camera = new THREE.PerspectiveCamera(
    45,
    container.clientWidth / container.clientHeight,
    0.1,
    1000,
);
camera.position.set(0, 1, 11);

const renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true });
renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
renderer.setSize(container.clientWidth, container.clientHeight);
container.appendChild(renderer.domElement);

const controls = new OrbitControls(camera, renderer.domElement);
controls.enableDamping = true;
controls.minDistance = 5.5;
controls.maxDistance = 28;

const ambient = new THREE.AmbientLight(0x334466, 0.25);
scene.add(ambient);

const sun = new THREE.DirectionalLight(0xffffff, 4.2);
sun.position.set(8, 4, 7);
scene.add(sun);

const START_ROTATION = Math.PI * 1.08;
const loader = new THREE.TextureLoader();
const dayMap = loader.load("/static/img/textures/earth-day.jpg");
dayMap.colorSpace = THREE.SRGBColorSpace;
dayMap.anisotropy = renderer.capabilities.getMaxAnisotropy();
const nightMap = loader.load("/static/img/textures/earth-night.jpg");
nightMap.colorSpace = THREE.SRGBColorSpace;

// Real satellite imagery (NASA Blue Marble); city lights glow through on the night side.
const earthMaterial = new THREE.MeshStandardMaterial({
    map: dayMap,
    emissiveMap: nightMap,
    emissive: new THREE.Color(0xffd9a0),
    emissiveIntensity: 0.85,
    roughness: 0.82,
    metalness: 0.02,
});

// Only let city lights glow where it is night: fade them out across the terminator.
const sunDirectionView = new THREE.Vector3();
earthMaterial.onBeforeCompile = (shader) => {
    shader.uniforms.sunDirection = { value: sunDirectionView };
    shader.fragmentShader = shader.fragmentShader
        .replace("void main() {", "uniform vec3 sunDirection;\nvoid main() {")
        .replace(
            "#include <emissivemap_fragment>",
            `#include <emissivemap_fragment>
            totalEmissiveRadiance *= smoothstep(0.12, -0.28, dot(normalize(normal), sunDirection));`,
        );
};

const earth = new THREE.Mesh(
    new THREE.SphereGeometry(3, 128, 128),
    earthMaterial,
);
earth.rotation.z = THREE.MathUtils.degToRad(-23.4);
// Open with India and Asia facing the viewer.
earth.rotation.y = START_ROTATION;
scene.add(earth);

const gridMaterial = new THREE.LineBasicMaterial({
    color: 0xa78bfa,
    transparent: true,
    opacity: 0.18,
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
gridGroup.rotation.y = START_ROTATION;
scene.add(gridGroup);

// Atmosphere: a soft blue rim that brightens toward the edge of the globe (Fresnel glow).
const atmosphere = new THREE.Mesh(
    new THREE.SphereGeometry(3.32, 96, 96),
    new THREE.ShaderMaterial({
        transparent: true,
        depthWrite: false,
        side: THREE.BackSide,
        blending: THREE.AdditiveBlending,
        uniforms: { glowColor: { value: new THREE.Color(0x5ab8ff) } },
        vertexShader: `
            varying vec3 vNormal;
            void main() {
                vNormal = normalize(normalMatrix * normal);
                gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0);
            }`,
        fragmentShader: `
            uniform vec3 glowColor;
            varying vec3 vNormal;
            void main() {
                float intensity = pow(0.72 - dot(vNormal, vec3(0.0, 0.0, 1.0)), 3.0);
                gl_FragColor = vec4(glowColor, 1.0) * intensity * 1.6;
            }`,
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
    // Lighting off: show the whole globe evenly lit, without city lights.
    earthMaterial.emissiveMap = event.target.checked ? nightMap : null;
    earthMaterial.emissive = new THREE.Color(event.target.checked ? 0xffd9a0 : 0xffffff);
    earthMaterial.emissiveIntensity = event.target.checked ? 0.85 : 0.0;
    ambient.intensity = event.target.checked ? 0.25 : 2.4;
    earthMaterial.needsUpdate = true;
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
    sunDirectionView.copy(sun.position).normalize().transformDirection(camera.matrixWorldInverse);
    renderer.render(scene, camera);
    requestAnimationFrame(animate);
}

window.addEventListener("resize", () => {
    camera.aspect = container.clientWidth / container.clientHeight;
    camera.updateProjectionMatrix();
    renderer.setSize(container.clientWidth, container.clientHeight);
});

requestAnimationFrame(animate);
