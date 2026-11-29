// Splash screen: stars accelerate into hyperspace streaks, then the screen irises open onto the page.
(() => {
  const splash = document.getElementById("splash");
  if (!splash || document.documentElement.classList.contains("no-splash")) {
    splash?.remove();
    return;
  }

  const canvas = document.getElementById("splashWarp");
  const ctx = canvas.getContext("2d");
  const line = document.getElementById("splashLine");
  const messages = ["Igniting engines", "Calibrating orbits", "Aligning telescopes", "Plotting trajectories", "Entering orbit"];
  const DURATION = 2700;
  let width, height, cx, cy, stars, start = performance.now(), finished = false;

  const resize = () => {
    const dpr = Math.min(window.devicePixelRatio || 1, 2);
    width = canvas.clientWidth; height = canvas.clientHeight; cx = width / 2; cy = height / 2;
    canvas.width = width * dpr; canvas.height = height * dpr;
    ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
  };
  resize();
  window.addEventListener("resize", resize);

  const spawn = () => ({ x: (Math.random() - 0.5) * width, y: (Math.random() - 0.5) * height, z: Math.random() * width, pz: 0,
    hue: [190, 255, 285, 320][(Math.random() * 4) | 0] });
  stars = Array.from({ length: 650 }, spawn);
  stars.forEach((s) => (s.pz = s.z));

  let messageIndex = 0;
  const ticker = setInterval(() => {
    messageIndex = Math.min(messageIndex + 1, messages.length - 1);
    line.textContent = messages[messageIndex];
  }, 520);

  const frame = (now) => {
    if (finished) return;
    const t = Math.min(1, (now - start) / DURATION);
    // speed builds slowly then rushes, like a jump to lightspeed
    const speed = 2 + 60 * t ** 3;
    ctx.fillStyle = `rgba(5, 3, 15, ${0.35 - t * 0.2})`;
    ctx.fillRect(0, 0, width, height);
    for (const s of stars) {
      s.pz = s.z;
      s.z -= speed;
      if (s.z < 1) { Object.assign(s, spawn()); s.z = width; s.pz = s.z; continue; }
      const k = width / 2;
      const x = cx + (s.x / s.z) * k, y = cy + (s.y / s.z) * k;
      const px = cx + (s.x / s.pz) * k, py = cy + (s.y / s.pz) * k;
      if (x < 0 || x > width || y < 0 || y > height) { Object.assign(s, spawn()); s.z = width; s.pz = s.z; continue; }
      const brightness = 1 - s.z / width;
      ctx.strokeStyle = `hsla(${s.hue}, 90%, ${70 + brightness * 25}%, ${0.25 + brightness * 0.75})`;
      ctx.lineWidth = Math.max(0.4, brightness * 2.6);
      ctx.beginPath(); ctx.moveTo(px, py); ctx.lineTo(x, y); ctx.stroke();
    }
    if (t >= 1) { finish(); return; }
    requestAnimationFrame(frame);
  };

  const finish = () => {
    if (finished) return;
    finished = true;
    clearInterval(ticker);
    try { sessionStorage.setItem("sohogi-splash", "1"); } catch (e) { /* private mode */ }
    line.textContent = "Welcome aboard";
    splash.classList.add("leaving");
    document.documentElement.classList.add("no-splash-pending");
    setTimeout(() => {
      splash.classList.add("gone");
      document.documentElement.classList.add("no-splash");
      splash.remove();
      window.dispatchEvent(new Event("resize")); // let 3D canvases size themselves now the page is visible
    }, 880);
  };

  document.getElementById("splashSkip").addEventListener("click", finish);
  splash.addEventListener("click", (e) => { if (e.target === splash || e.target === canvas) finish(); });
  window.addEventListener("keydown", (e) => { if (["Escape", "Enter", " "].includes(e.key)) finish(); }, { once: true });
  requestAnimationFrame(frame);
})();
