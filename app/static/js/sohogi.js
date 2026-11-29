// Sohogi shared behaviour: animated starfield, navigation menus, scroll reveal and number counters.
(() => {
  const reduceMotion = window.matchMedia("(prefers-reduced-motion: reduce)").matches;

  // ------------------------------------------------------------ starfield
  const canvas = document.getElementById("starfield");
  if (canvas) {
    const ctx = canvas.getContext("2d");
    let stars = [], shooting = null, width = 0, height = 0, dpr = 1, scrollY = window.scrollY;

    const resize = () => {
      dpr = Math.min(window.devicePixelRatio || 1, 2);
      width = canvas.clientWidth; height = canvas.clientHeight;
      canvas.width = width * dpr; canvas.height = height * dpr;
      ctx.setTransform(dpr, 0, 0, dpr, 0, 0);
      const count = Math.round(Math.min(420, (width * height) / 4200));
      const palette = ["255,255,255", "200,220,255", "190,170,255", "160,235,255", "255,210,235"];
      stars = Array.from({ length: count }, () => ({
        x: Math.random() * width,
        y: Math.random() * height,
        r: Math.random() ** 2.4 * 1.7 + 0.25,
        depth: Math.random() * 0.8 + 0.2,
        phase: Math.random() * Math.PI * 2,
        speed: Math.random() * 0.02 + 0.004,
        color: palette[(Math.random() * palette.length) | 0],
      }));
    };

    const draw = (t) => {
      ctx.clearRect(0, 0, width, height);
      for (const s of stars) {
        const twinkle = reduceMotion ? 0.8 : 0.55 + 0.45 * Math.sin(s.phase + t * s.speed * 0.06);
        const y = (((s.y - scrollY * s.depth * 0.15) % height) + height) % height;
        ctx.beginPath();
        ctx.fillStyle = `rgba(${s.color},${twinkle * (0.35 + s.depth * 0.65)})`;
        ctx.arc(s.x, y, s.r, 0, Math.PI * 2);
        ctx.fill();
        if (s.r > 1.35) { // a soft glow on the brightest stars
          ctx.beginPath();
          ctx.fillStyle = `rgba(${s.color},${twinkle * 0.12})`;
          ctx.arc(s.x, y, s.r * 4, 0, Math.PI * 2);
          ctx.fill();
        }
      }
      if (!reduceMotion) {
        if (!shooting && Math.random() < 0.0035) {
          shooting = { x: Math.random() * width * 0.8, y: Math.random() * height * 0.4, life: 0, angle: Math.PI / 5 + Math.random() * 0.3 };
        }
        if (shooting) {
          shooting.life += 1;
          const len = 140, progress = shooting.life * 14;
          const x = shooting.x + Math.cos(shooting.angle) * progress;
          const y = shooting.y + Math.sin(shooting.angle) * progress;
          const g = ctx.createLinearGradient(x, y, x - Math.cos(shooting.angle) * len, y - Math.sin(shooting.angle) * len);
          const alpha = Math.max(0, 1 - shooting.life / 45);
          g.addColorStop(0, `rgba(255,255,255,${alpha})`);
          g.addColorStop(1, "rgba(167,139,250,0)");
          ctx.strokeStyle = g; ctx.lineWidth = 1.6;
          ctx.beginPath(); ctx.moveTo(x, y);
          ctx.lineTo(x - Math.cos(shooting.angle) * len, y - Math.sin(shooting.angle) * len); ctx.stroke();
          if (shooting.life > 45) shooting = null;
        }
        requestAnimationFrame(draw);
      }
    };

    resize();
    window.addEventListener("resize", resize);
    window.addEventListener("scroll", () => { scrollY = window.scrollY; }, { passive: true });
    requestAnimationFrame(draw);
  }

  // ------------------------------------------------------------ navigation
  const toggle = document.querySelector(".nav-toggle");
  toggle?.addEventListener("click", () => {
    const open = document.body.classList.toggle("menu-open");
    toggle.setAttribute("aria-expanded", String(open));
  });
  document.querySelectorAll(".nav-menu > li > button.nav-link").forEach((button) => {
    button.addEventListener("click", () => {
      const item = button.parentElement;
      const open = !item.classList.contains("open");
      document.querySelectorAll(".nav-menu > li.open").forEach((other) => other !== item && other.classList.remove("open"));
      item.classList.toggle("open", open);
      button.setAttribute("aria-expanded", String(open));
    });
  });
  document.addEventListener("click", (event) => {
    if (!event.target.closest(".nav-menu")) {
      document.querySelectorAll(".nav-menu > li.open").forEach((item) => item.classList.remove("open"));
    }
  });
  document.addEventListener("keydown", (event) => {
    if (event.key === "Escape") {
      document.body.classList.remove("menu-open");
      document.querySelectorAll(".nav-menu > li.open").forEach((item) => item.classList.remove("open"));
    }
  });

  // ------------------------------------------------------------ scroll reveal
  const revealAll = () => document.querySelectorAll(".reveal:not(.in)").forEach((el) => el.classList.add("in"));
  if (reduceMotion || !("IntersectionObserver" in window)) {
    revealAll();
  } else {
    const observer = new IntersectionObserver((entries) => {
      for (const entry of entries) {
        if (entry.isIntersecting) { entry.target.classList.add("in"); observer.unobserve(entry.target); }
      }
    }, { rootMargin: "0px 0px -8% 0px", threshold: 0.06 });
    const watch = (root = document) => root.querySelectorAll(".reveal:not(.in)").forEach((el) => observer.observe(el));
    watch();
    // Stagger cards inside a grid marked data-stagger.
    document.querySelectorAll("[data-stagger]").forEach((grid) => {
      [...grid.children].forEach((child, i) => child.style.setProperty("--d", `${Math.min(i, 12) * 0.05}s`));
    });
    window.SohogiReveal = watch;
    setTimeout(revealAll, 2500); // never leave content hidden if an observer misses it
  }

  // ------------------------------------------------------------ animated numbers
  const counters = document.querySelectorAll("[data-count]");
  const animate = (el) => {
    const target = parseFloat(el.dataset.count);
    if (!Number.isFinite(target)) return;
    if (reduceMotion) { el.textContent = target.toLocaleString(); return; }
    const start = performance.now(), duration = 1400;
    const step = (now) => {
      const p = Math.min(1, (now - start) / duration);
      el.textContent = Math.round(target * (1 - (1 - p) ** 3)).toLocaleString();
      if (p < 1) requestAnimationFrame(step);
    };
    requestAnimationFrame(step);
  };
  if ("IntersectionObserver" in window) {
    const countObserver = new IntersectionObserver((entries) => {
      entries.forEach((e) => { if (e.isIntersecting) { animate(e.target); countObserver.unobserve(e.target); } });
    });
    counters.forEach((el) => countObserver.observe(el));
  } else {
    counters.forEach(animate);
  }

  // ------------------------------------------------------------ pointer glow on cards
  if (!reduceMotion) {
    document.addEventListener("pointermove", (event) => {
      const card = event.target.closest?.(".card, .hero");
      if (!card) return;
      const rect = card.getBoundingClientRect();
      card.style.setProperty("--mx", `${event.clientX - rect.left}px`);
      card.style.setProperty("--my", `${event.clientY - rect.top}px`);
    }, { passive: true });
  }
})();
