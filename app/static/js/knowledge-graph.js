// Knowledge graph: a force-directed map of organizations and their relationships (D3).
(() => {
  const stage = document.getElementById("graphCanvas");
  const inspector = document.getElementById("graphInspector");
  const statusEl = document.getElementById("graphStatus");
  const countrySelect = document.getElementById("graphCountry");
  const findInput = document.getElementById("graphFind");
  const COLORS = { direct: "#22d3ee", supporting: "#fbbf24", enabling: "#a78bfa" };
  const colorOf = (n) => COLORS[n.relevance] || "#a78bfa";
  const esc = (v) => String(v ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#039;" }[c]));

  let simulation, svg, zoom, nodeSel, linkSel, labelSel, currentLinks = [];

  async function load() {
    statusEl.textContent = "Loading…";
    const params = new URLSearchParams({ limit: "400" });
    if (countrySelect.value) params.set("country", countrySelect.value);
    try {
      const data = await fetch(`/knowledge-graph?${params}`).then((r) => r.json());
      render(data);
      statusEl.textContent = `${data.node_count} organizations · ${data.edge_count} links`;
    } catch (error) {
      statusEl.textContent = "Couldn't load the graph";
    }
  }

  function render(data) {
    simulation?.stop();
    stage.querySelector("svg")?.remove();
    const width = stage.clientWidth, height = stage.clientHeight;
    const nodes = data.nodes.map((d) => ({ ...d }));
    const ids = new Set(nodes.map((n) => n.id));
    const links = data.edges.filter((e) => ids.has(e.source) && ids.has(e.target)).map((d) => ({ ...d }));
    currentLinks = links;
    const degree = {};
    links.forEach((l) => { degree[l.source] = (degree[l.source] || 0) + 1; degree[l.target] = (degree[l.target] || 0) + 1; });
    nodes.forEach((n) => (n.r = 4 + Math.min(10, Math.sqrt(degree[n.id] || 0) * 2.2)));

    svg = d3.select(stage).insert("svg", ":first-child").attr("viewBox", [0, 0, width, height]);
    const defs = svg.append("defs");
    const glow = defs.append("filter").attr("id", "nodeGlow").attr("x", "-100%").attr("y", "-100%").attr("width", "300%").attr("height", "300%");
    glow.append("feGaussianBlur").attr("stdDeviation", 3.2).attr("result", "blur");
    const merge = glow.append("feMerge");
    merge.append("feMergeNode").attr("in", "blur");
    merge.append("feMergeNode").attr("in", "SourceGraphic");

    const world = svg.append("g");
    zoom = d3.zoom().scaleExtent([0.25, 5]).on("zoom", (e) => {
      world.attr("transform", e.transform);
      labelSel?.attr("opacity", (d) => (e.transform.k > 1.4 || d.r > 9 ? 1 : 0));
    });
    svg.call(zoom);

    linkSel = world.append("g").attr("stroke", "#8b7cf6").attr("stroke-opacity", 0.22)
      .selectAll("line").data(links).join("line").attr("stroke-width", 1);

    nodeSel = world.append("g").selectAll("circle").data(nodes).join("circle")
      .attr("r", (d) => d.r).attr("fill", colorOf).attr("filter", "url(#nodeGlow)")
      .attr("stroke", "rgba(255,255,255,.7)").attr("stroke-width", 0.6).style("cursor", "pointer")
      .on("click", (e, d) => { e.stopPropagation(); select(d); })
      .on("mouseenter", (e, d) => highlight(d)).on("mouseleave", () => highlight(null))
      .call(d3.drag()
        .on("start", (e, d) => { if (!e.active) simulation.alphaTarget(0.3).restart(); d.fx = d.x; d.fy = d.y; })
        .on("drag", (e, d) => { d.fx = e.x; d.fy = e.y; })
        .on("end", (e, d) => { if (!e.active) simulation.alphaTarget(0); d.fx = null; d.fy = null; }));
    nodeSel.append("title").text((d) => d.name);

    labelSel = world.append("g").selectAll("text").data(nodes).join("text")
      .text((d) => d.label).attr("font-size", 10).attr("font-family", "Inter, sans-serif")
      .attr("fill", "#dfe2ff").attr("pointer-events", "none").attr("dx", (d) => d.r + 4).attr("dy", 3)
      .attr("opacity", (d) => (d.r > 9 ? 1 : 0)).style("paint-order", "stroke").attr("stroke", "#05030f").attr("stroke-width", 3);

    svg.on("click", () => highlight(null));

    simulation = d3.forceSimulation(nodes)
      .force("link", d3.forceLink(links).id((d) => d.id).distance(70).strength(0.5))
      .force("charge", d3.forceManyBody().strength(-160))
      .force("center", d3.forceCenter(width / 2, height / 2))
      .force("collision", d3.forceCollide((d) => d.r + 4))
      .force("x", d3.forceX(width / 2).strength(0.07))
      .force("y", d3.forceY(height / 2).strength(0.09))
      .on("tick", () => {
        linkSel.attr("x1", (d) => d.source.x).attr("y1", (d) => d.source.y).attr("x2", (d) => d.target.x).attr("y2", (d) => d.target.y);
        nodeSel.attr("cx", (d) => d.x).attr("cy", (d) => d.y);
        labelSel.attr("x", (d) => d.x).attr("y", (d) => d.y);
      });
  }

  const neighbours = (d) => {
    const set = new Set([d.id]);
    currentLinks.forEach((l) => {
      if (l.source.id === d.id) set.add(l.target.id);
      if (l.target.id === d.id) set.add(l.source.id);
    });
    return set;
  };

  function highlight(d) {
    if (!nodeSel) return;
    if (!d) {
      nodeSel.attr("opacity", 1); linkSel.attr("stroke-opacity", 0.22).attr("stroke", "#8b7cf6");
      labelSel.attr("opacity", (n) => (n.r > 9 ? 1 : 0));
      return;
    }
    const near = neighbours(d);
    nodeSel.attr("opacity", (n) => (near.has(n.id) ? 1 : 0.12));
    labelSel.attr("opacity", (n) => (near.has(n.id) ? 1 : 0));
    linkSel.attr("stroke-opacity", (l) => (l.source.id === d.id || l.target.id === d.id ? 0.9 : 0.04))
      .attr("stroke", (l) => (l.source.id === d.id || l.target.id === d.id ? colorOf(d) : "#8b7cf6"));
  }

  function select(d) {
    highlight(d);
    const related = currentLinks.filter((l) => l.source.id === d.id || l.target.id === d.id);
    const items = related.slice(0, 14).map((l) => {
      const other = l.source.id === d.id ? l.target : l.source;
      return `<a href="${esc(other.url)}"><span><strong>${esc(other.label)}</strong><br><small>${esc((l.relationship || l.type || "related").replaceAll("_", " "))}</small></span></a>`;
    }).join("");
    inspector.innerHTML = `
      <span class="eyebrow" style="color:${colorOf(d)}">${esc(d.relevance)} connection</span>
      <h3 style="margin-top:12px">${esc(d.label)}</h3>
      <p class="muted">${esc(d.name)}</p>
      <div class="facts" style="grid-template-columns:1fr 1fr;margin:14px 0">
        <div class="fact"><span>Type</span><strong>${esc((d.type || "").replaceAll("_", " "))}</strong></div>
        <div class="fact"><span>Country</span><strong>${esc(d.country)}</strong></div>
      </div>
      <h4 style="font-size:.95rem">${related.length} connection${related.length === 1 ? "" : "s"}</h4>
      <div class="link-list">${items || '<p class="muted">No recorded relationships.</p>'}</div>
      ${d.url ? `<p style="margin-top:16px"><a class="btn btn-sm btn-primary" href="${esc(d.url)}">Open profile</a></p>` : ""}`;
  }

  findInput.addEventListener("input", () => {
    const q = findInput.value.toLowerCase().trim();
    if (!q || !nodeSel) { highlight(null); return; }
    const match = nodeSel.data().find((n) => `${n.label} ${n.name}`.toLowerCase().includes(q));
    if (match) {
      select(match);
      svg.transition().duration(600).call(zoom.transform, d3.zoomIdentity.translate(stage.clientWidth / 2, stage.clientHeight / 2).scale(2).translate(-match.x, -match.y));
    }
  });
  document.getElementById("resetView").addEventListener("click", () => {
    highlight(null);
    svg?.transition().duration(600).call(zoom.transform, d3.zoomIdentity);
    simulation?.alpha(0.6).restart();
  });
  countrySelect.addEventListener("change", load);
  let resizeTimer;
  window.addEventListener("resize", () => { clearTimeout(resizeTimer); resizeTimer = setTimeout(load, 300); });
  load();
})();
