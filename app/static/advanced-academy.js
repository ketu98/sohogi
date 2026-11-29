const modules = JSON.parse(document.getElementById("advancedData").textContent);
const moduleMap = new Map(modules.map(item => [item.id, item]));
const cards = [...document.querySelectorAll(".module-card")];
let levelFilter = "";

const searchInput = document.getElementById("moduleSearch");
const trackFilter = document.getElementById("trackFilter");
const emptyState = document.getElementById("noModules");
const dialog = document.getElementById("moduleDialog");
const readerContent = document.getElementById("readerContent");

function applyFilters() {
    const query = searchInput.value.trim().toLowerCase();
    let visible = 0;

    cards.forEach(card => {
        const show =
            (!levelFilter || card.dataset.level === levelFilter) &&
            (!trackFilter.value || card.dataset.track === trackFilter.value) &&
            (!query || card.dataset.search.includes(query));

        card.hidden = !show;
        if (show) visible += 1;
    });

    emptyState.hidden = visible > 0;
}

document.querySelectorAll(".pathways button").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelectorAll(".pathways button")
            .forEach(item => item.classList.remove("active"));
        button.classList.add("active");
        levelFilter = button.dataset.level;
        applyFilters();
    });
});

searchInput.addEventListener("input", applyFilters);
trackFilter.addEventListener("input", applyFilters);

document.querySelectorAll("[data-scroll]").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelector(button.dataset.scroll)
            ?.scrollIntoView({ behavior: "smooth" });
    });
});

function escapeHtml(value) {
    return String(value ?? "")
        .replaceAll("&", "&amp;")
        .replaceAll("<", "&lt;")
        .replaceAll(">", "&gt;")
        .replaceAll('"', "&quot;")
        .replaceAll("'", "&#039;");
}

function renderTable(rows) {
    if (!rows?.length) return "";
    const [header, ...body] = rows;

    return `
        <div class="comparison-table-wrap">
        <table class="comparison-table">
            <thead><tr>${header.map(cell => `<th>${escapeHtml(cell)}</th>`).join("")}</tr></thead>
            <tbody>
                ${body.map(row => `<tr>${row.map(cell => `<td>${escapeHtml(cell)}</td>`).join("")}</tr>`).join("")}
            </tbody>
        </table>
        </div>
    `;
}

function renderProcess(items) {
    if (!items?.length) return "";
    return `
        <div class="process-flow">
            ${items.map((item, index) => `
                <div class="process-step">
                    <span>${String(index + 1).padStart(2, "0")}</span>
                    <strong>${escapeHtml(item)}</strong>
                </div>
                ${index < items.length - 1 ? '<i aria-hidden="true">→</i>' : ""}
            `).join("")}
        </div>
    `;
}

function renderEquationBreakdown(data) {
    if (!data) return "";
    return `
        <div class="inline-equation">
            <code>${escapeHtml(data.equation)}</code>
            <div class="symbol-table">
                ${data.symbols.map(row => `
                    <div>
                        <strong>${escapeHtml(row[0])}</strong>
                        <span>${escapeHtml(row[1])}</span>
                        <small>${escapeHtml(row[2])}</small>
                    </div>
                `).join("")}
            </div>
        </div>
    `;
}

function renderChapter(chapter, index) {
    const paragraphs = (chapter.paragraphs || [])
        .map(paragraph => `<p>${escapeHtml(paragraph)}</p>`)
        .join("");

    const keyPoints = chapter.key_points?.length
        ? `<div class="chapter-callout key-points">
            <strong>KEY ENGINEERING POINTS</strong>
            <ul>${chapter.key_points.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
           </div>`
        : "";

    const examples = chapter.case_examples?.length
        ? `<div class="example-grid">
            ${chapter.case_examples.map(item => `<article><span>REAL EXAMPLE</span><p>${escapeHtml(item)}</p></article>`).join("")}
           </div>`
        : "";

    const misconception = chapter.misconception
        ? `<div class="chapter-callout misconception">
            <strong>COMMON MISCONCEPTION</strong>
            <p>${escapeHtml(chapter.misconception)}</p>
           </div>`
        : "";

    const nestedSummary = chapter.summary_box?.length
        ? `<div class="chapter-callout key-points">
            <strong>CASE-STUDY CONCLUSIONS</strong>
            <ul>${chapter.summary_box.map(item => `<li>${escapeHtml(item)}</li>`).join("")}</ul>
           </div>`
        : "";

    return `
        <section class="reader-section chapter-section" id="chapter-${index + 1}">
            <div class="section-number">${String(index + 1).padStart(2, "0")}</div>
            <div>
                <span class="section-kicker">CHAPTER ${String(index + 1).padStart(2, "0")}</span>
                <h3>${escapeHtml(chapter.title)}</h3>
                <div class="chapter-text">${paragraphs}</div>
                ${renderProcess(chapter.process)}
                ${renderTable(chapter.comparison)}
                ${renderEquationBreakdown(chapter.equation_breakdown)}
                ${keyPoints}
                ${examples}
                ${misconception}
                ${nestedSummary}
            </div>
        </section>
    `;
}

function visualSvg(type) {
    const visuals = {
        "stellar-evolution": `
            <svg viewBox="0 0 1100 390" role="img" aria-label="Stellar evolution diagram">
                <defs>
                    <radialGradient id="starA"><stop stop-color="#fff8bf"/><stop offset=".45" stop-color="#ffd35f"/><stop offset="1" stop-color="#e76520"/></radialGradient>
                    <radialGradient id="planetA"><stop stop-color="#7ed8ff"/><stop offset=".6" stop-color="#2467bf"/><stop offset="1" stop-color="#071f50"/></radialGradient>
                </defs>
                <rect width="1100" height="390" fill="#020817"/>
                <g fill="#fff" opacity=".6">${Array.from({length:55},(_,i)=>`<circle cx="${(i*193)%1080+10}" cy="${(i*79)%350+15}" r="${i%4===0?2:1}"/>`).join("")}</g>
                <circle cx="120" cy="195" r="62" fill="url(#planetA)"/>
                <text x="120" y="292" text-anchor="middle">Rocky planet</text>
                <ellipse cx="330" cy="195" rx="92" ry="62" fill="#dca76f"/>
                <ellipse cx="330" cy="195" rx="120" ry="12" fill="none" stroke="#e9c78c" stroke-width="12"/>
                <text x="330" y="292" text-anchor="middle">Giant planet</text>
                <circle cx="545" cy="195" r="55" fill="#acaeb6"/>
                <g fill="#858995"><circle cx="525" cy="175" r="8"/><circle cx="560" cy="210" r="12"/><circle cx="570" cy="165" r="5"/></g>
                <text x="545" y="292" text-anchor="middle">Small body</text>
                <circle cx="750" cy="195" r="72" fill="url(#starA)" filter="drop-shadow(0 0 22px #ffad35)"/>
                <text x="750" y="292" text-anchor="middle">Main-sequence star</text>
                <circle cx="965" cy="195" r="43" fill="#030303" stroke="#ffad3c" stroke-width="14"/>
                <ellipse cx="965" cy="195" rx="92" ry="20" fill="none" stroke="#f47c37" stroke-width="8"/>
                <text x="965" y="292" text-anchor="middle">Compact remnant</text>
                <path d="M190 195h48M422 195h62M602 195h75M826 195h76" stroke="#6ba8ff" stroke-width="3" marker-end="url(#arrow)"/>
                <text x="550" y="55" text-anchor="middle" class="visual-title">Composition, mass and time shape celestial evolution</text>
            </svg>
        `,
        "orbit-transfer": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <circle cx="300" cy="205" r="85" fill="#216bc5"/>
                <circle cx="300" cy="205" r="112" fill="none" stroke="#5b92df" stroke-width="3"/>
                <ellipse cx="550" cy="205" rx="360" ry="130" fill="none" stroke="#ffc75d" stroke-width="4" stroke-dasharray="12 10"/>
                <circle cx="900" cy="205" r="8" fill="#ffd46d"/>
                <circle cx="412" cy="205" r="8" fill="#7ed7ff"/>
                <path d="M405 170q40-45 86-55" fill="none" stroke="#64d7ed" stroke-width="5"/>
                <path d="M892 170q-40-45-82-55" fill="none" stroke="#64d7ed" stroke-width="5"/>
                <text x="300" y="325" text-anchor="middle">Initial circular orbit</text>
                <text x="550" y="70" text-anchor="middle" class="visual-title">Two burns connect circular orbits through a transfer ellipse</text>
                <text x="548" y="362" text-anchor="middle">Transfer orbit</text>
                <text x="412" y="155" text-anchor="middle">Burn 1</text>
                <text x="900" y="155" text-anchor="middle">Burn 2</text>
            </svg>
        `,
        "rocket-cutaway": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <g transform="translate(440 22)">
                    <path d="M110 0Q165 45 175 92H45Q55 45 110 0" fill="#edf3fb"/>
                    <rect x="45" y="92" width="130" height="55" fill="#4b8fdc"/>
                    <rect x="45" y="147" width="130" height="70" fill="#d6dee9"/>
                    <rect x="45" y="217" width="130" height="118" fill="#8fa3ba"/>
                    <path d="M65 335h90l28 45H37z" fill="#d85f62"/>
                    <rect x="-5" y="215" width="38" height="140" rx="14" fill="#cdd7e4"/>
                    <rect x="187" y="215" width="38" height="140" rx="14" fill="#cdd7e4"/>
                    <path d="M72 380q38 75 76 0" fill="#ffad45"/>
                </g>
                <g font-size="18">
                    <path d="M620 70h180" stroke="#6ba8ff"/><text x="815" y="77">Payload fairing and payload</text>
                    <path d="M620 135h180" stroke="#6ba8ff"/><text x="815" y="142">Avionics and upper stage</text>
                    <path d="M620 250h180" stroke="#6ba8ff"/><text x="815" y="257">Core propellant tanks</text>
                    <path d="M420 280H245" stroke="#6ba8ff"/><text x="65" y="287">Solid or liquid boosters</text>
                    <path d="M620 340h180" stroke="#6ba8ff"/><text x="815" y="347">Engines and thrust structure</text>
                </g>
                <text x="550" y="28" text-anchor="middle" class="visual-title">A launch vehicle is a stack of interdependent systems</text>
            </svg>
        `,
        "propellant-comparison": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                ${[
                    ["LOX / RP-1","#efc66b","Dense · high thrust","Falcon 9 / boosters"],
                    ["LOX / LH₂","#8edaff","Highest chemical Isp","Cryogenic upper stages"],
                    ["LOX / CH₄","#65d9b0","Clean · reusable","Raptor / BE-4"],
                    ["Hypergolic","#df79a8","Storable · instant ignition","Spacecraft engines"],
                    ["Solid grain","#ee795d","Simple · powerful","Boosters"]
                ].map((x,i)=>`
                    <g transform="translate(${55+i*210} 92)">
                        <rect width="170" height="205" rx="18" fill="#07162e" stroke="#3f6fae"/>
                        <rect x="20" y="25" width="130" height="72" rx="12" fill="${x[1]}" opacity=".85"/>
                        <text x="85" y="130" text-anchor="middle" font-weight="700">${x[0]}</text>
                        <text x="85" y="162" text-anchor="middle" font-size="14">${x[2]}</text>
                        <text x="85" y="188" text-anchor="middle" font-size="13" fill="#91a7c7">${x[3]}</text>
                    </g>`).join("")}
                <text x="550" y="48" text-anchor="middle" class="visual-title">Propellant selection is a mission-level trade-off</text>
            </svg>
        `,
        "engine-cutaway": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <g transform="translate(220 32)">
                    <rect x="0" y="18" width="150" height="95" rx="18" fill="#2667a9"/><text x="75" y="72" text-anchor="middle">Fuel tank</text>
                    <rect x="0" y="235" width="150" height="95" rx="18" fill="#4592bd"/><text x="75" y="290" text-anchor="middle">Oxidizer tank</text>
                    <circle cx="315" cy="94" r="54" fill="#758ba5"/><text x="315" y="100" text-anchor="middle">Turbopump</text>
                    <rect x="470" y="95" width="150" height="120" rx="24" fill="#bd6a48"/><text x="545" y="160" text-anchor="middle">Chamber</text>
                    <path d="M490 215h110l55 120H435z" fill="#aebdce"/><text x="545" y="286" text-anchor="middle" fill="#071020">Nozzle</text>
                    <path d="M150 65H260" stroke="#65d9ee" stroke-width="8"/><path d="M150 282H260" stroke="#79a8ff" stroke-width="8"/>
                    <path d="M369 110H470" stroke="#ffc65c" stroke-width="10"/>
                    <path d="M515 334q30 62 60 0" fill="#ff9e42"/>
                </g>
                <text x="550" y="27" text-anchor="middle" class="visual-title">Liquid engine functional cutaway</text>
            </svg>
        `,
        "cycle-flow": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <g transform="translate(80 80)">
                    <rect x="0" width="150" height="100" rx="16" fill="#245b9c"/><text x="75" y="56" text-anchor="middle">Fuel</text>
                    <rect x="0" y="150" width="150" height="100" rx="16" fill="#438ab6"/><text x="75" y="206" text-anchor="middle">Oxidizer</text>
                    <circle cx="330" cy="125" r="64" fill="#758aa3"/><text x="330" y="132" text-anchor="middle">Pumps</text>
                    <rect x="510" y="15" width="170" height="100" rx="16" fill="#8d603f"/><text x="595" y="71" text-anchor="middle">Preburner / gas generator</text>
                    <rect x="770" y="105" width="170" height="130" rx="20" fill="#b75c42"/><text x="855" y="176" text-anchor="middle">Main chamber</text>
                    <path d="M150 50H270M150 200H270M394 115H510M680 65Q760 65 770 130M394 155Q610 260 770 205" fill="none" stroke="#6bd8ed" stroke-width="8"/>
                </g>
                <text x="550" y="36" text-anchor="middle" class="visual-title">Engine cycles differ in how they power pumps and route exhaust</text>
            </svg>
        `,
        "propulsion-spectrum": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <path d="M100 305H1000" stroke="#527ab3" stroke-width="4"/>
                <path d="M100 305V55" stroke="#527ab3" stroke-width="4"/>
                <text x="530" y="360" text-anchor="middle">Specific impulse / efficiency →</text>
                <text x="38" y="190" transform="rotate(-90 38 190)" text-anchor="middle">Thrust →</text>
                ${[
                    [200,95,42,"Chemical"],
                    [430,180,34,"Nuclear thermal"],
                    [650,245,27,"Hall"],
                    [820,270,24,"Ion"],
                    [940,287,20,"Solar sail"]
                ].map(x=>`<circle cx="${x[0]}" cy="${x[1]}" r="${x[2]}" fill="#62a8ff" opacity=".85"/><text x="${x[0]}" y="${x[1]+5}" text-anchor="middle">${x[3]}</text>`).join("")}
                <text x="550" y="35" text-anchor="middle" class="visual-title">Propulsion systems occupy different thrust–efficiency regimes</text>
            </svg>
        `,
        "mission-architecture": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <circle cx="130" cy="205" r="72" fill="#276ac0"/><text x="130" y="305" text-anchor="middle">Earth</text>
                <circle cx="930" cy="205" r="55" fill="#b84d39"/><text x="930" y="305" text-anchor="middle">Destination</text>
                <path d="M200 205C360 20 700 20 875 205" fill="none" stroke="#ffc75f" stroke-width="5" stroke-dasharray="13 9"/>
                <path d="M200 205C410 330 670 330 875 205" fill="none" stroke="#60d7ed" stroke-width="4"/>
                <g transform="translate(520 82)"><rect width="95" height="38" rx="8" fill="#dce5ef"/><path d="M95 19h55" stroke="#7aa7df" stroke-width="7"/><text x="48" y="26" text-anchor="middle" fill="#071020">Spacecraft</text></g>
                <text x="550" y="350" text-anchor="middle">Multiple trajectories trade time, energy and payload</text>
            </svg>
        `,
        "gnc-loop": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                ${[
                    [90,"Sensors"],[315,"Navigation"],[540,"Guidance"],[765,"Control"],[940,"Vehicle"]
                ].map((x,i)=>`<g transform="translate(${x[0]} 135)"><rect width="150" height="100" rx="17" fill="${i===4?"#8d5a3e":"#123563"}" stroke="#5d94d9"/><text x="75" y="58" text-anchor="middle">${x[1]}</text></g>`).join("")}
                <path d="M240 185H315M465 185H540M690 185H765M915 185H940" stroke="#63d7eb" stroke-width="7"/>
                <path d="M1015 235C1000 330 160 330 165 238" fill="none" stroke="#ffc65c" stroke-width="5" stroke-dasharray="11 8"/>
                <text x="550" y="56" text-anchor="middle" class="visual-title">Guidance, navigation and control form a continuous feedback loop</text>
            </svg>
        `,
        "entry-sequence": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <path d="M60 80C350 75 500 130 680 240S930 320 1060 310" fill="none" stroke="#5ba4ef" stroke-width="5" stroke-dasharray="13 9"/>
                <path d="M0 315Q550 235 1100 315V390H0z" fill="#183d63"/>
                ${[
                    [135,88,"Entry"],[340,115,"Peak heating"],[555,190,"Parachute / lift"],[760,275,"Powered descent"],[965,305,"Landing"]
                ].map((x,i)=>`<circle cx="${x[0]}" cy="${x[1]}" r="18" fill="${i===1?"#ff9850":"#ffd064"}"/><text x="${x[0]}" y="${x[1]-30}" text-anchor="middle">${x[2]}</text>`).join("")}
                <text x="550" y="45" text-anchor="middle" class="visual-title">Entry, descent and landing is a timed energy-management sequence</text>
            </svg>
        `,
        "life-support-loop": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                <circle cx="550" cy="195" r="75" fill="#1a497f"/><text x="550" y="201" text-anchor="middle">CREW</text>
                ${[
                    [550,40,"Oxygen"],[825,120,"Water"],[825,275,"Waste"],[550,350,"Thermal"],[275,275,"CO₂ removal"],[275,120,"Food"]
                ].map(x=>`<g><rect x="${x[0]-72}" y="${x[1]-28}" width="144" height="56" rx="13" fill="#0d2c55" stroke="#558ed5"/><text x="${x[0]}" y="${x[1]+5}" text-anchor="middle">${x[2]}</text><path d="M${x[0]} ${x[1]+28}Q550 195 550 195" fill="none" stroke="#64d8ec" stroke-width="3"/></g>`).join("")}
                <text x="550" y="24" text-anchor="middle" class="visual-title">Human life support is a set of closed and partially closed loops</text>
            </svg>
        `,
        "mars-architecture": `
            <svg viewBox="0 0 1100 390">
                <rect width="1100" height="390" fill="#020817"/>
                ${[
                    [60,"Earth launch"],[265,"Transit habitat"],[470,"Mars entry"],[675,"Surface systems"],[880,"Ascent and return"]
                ].map((x,i)=>`<g transform="translate(${x[0]} 130)"><rect width="160" height="115" rx="18" fill="${i===3?"#6e3e32":"#0e315d"}" stroke="#578fd3"/><text x="80" y="62" text-anchor="middle">${x[1]}</text></g>${i<4?`<path d="M${x[0]+160} 187H${x[0]+205}" stroke="#ffc85f" stroke-width="6"/>`:""}`).join("")}
                <text x="550" y="65" text-anchor="middle" class="visual-title">A crewed Mars mission is a chain of dependent systems</text>
                <text x="550" y="310" text-anchor="middle">Failure in one phase can change the entire mission architecture</text>
            </svg>
        `
    };

    return visuals[type] || visuals["rocket-cutaway"];
}

function buildToc(module) {
    const items = [
        ["section-objectives", "Lesson overview"],
        ...module.chapters.map((chapter, index) => [
            `chapter-${index + 1}`,
            `${String(index + 1).padStart(2, "0")} · ${chapter.title}`,
        ]),
        ...(module.equation ? [["section-equation", "Key equation"]] : []),
        ["section-case", "Real example"],
        ["section-revision", "Revision"],
        ["section-related", "Related resources"],
    ];

    document.getElementById("dToc").innerHTML = items
        .map(([id, label]) => `<a href="#${id}" data-reader-target="${id}">${escapeHtml(label)}</a>`)
        .join("");

    document.querySelectorAll("[data-reader-target]").forEach(link => {
        link.addEventListener("click", event => {
            event.preventDefault();
            document.getElementById(link.dataset.readerTarget)
                ?.scrollIntoView({ behavior: "smooth", block: "start" });
        });
    });
}

function openModule(moduleId) {
    const module = moduleMap.get(moduleId);
    if (!module) return;

    document.getElementById("dTrack").textContent = module.track;
    document.getElementById("dLevel").textContent = module.level;
    document.getElementById("dDuration").textContent = `${module.duration_minutes} min`;
    document.getElementById("dTitle").textContent = module.title;
    document.getElementById("dSummary").textContent = module.summary;
    document.getElementById("dDifficulty").textContent = module.difficulty_note;
    document.getElementById("dObjectives").innerHTML =
        module.objectives.map(item => `<li>${escapeHtml(item)}</li>`).join("");

    document.getElementById("lessonVisual").innerHTML =
        visualSvg(module.visual_type);

    document.getElementById("dChapters").innerHTML =
        module.chapters.map(renderChapter).join("");

    const equationSection = document.getElementById("section-equation");
    equationSection.hidden = !module.equation;
    document.getElementById("dEquation").textContent = module.equation || "";

    const breakdown = module.chapters
        .map(chapter => chapter.equation_breakdown)
        .find(Boolean);

    document.getElementById("dEquationSymbols").innerHTML =
        breakdown?.symbols?.map(row => `
            <div>
                <strong>${escapeHtml(row[0])}</strong>
                <span>${escapeHtml(row[1])}</span>
                <small>${escapeHtml(row[2])}</small>
            </div>
        `).join("") || "";

    document.getElementById("dCase").textContent = module.case_study;
    document.getElementById("dSummaryBox").innerHTML =
        module.summary_box.map(item => `<li>${escapeHtml(item)}</li>`).join("");
    document.getElementById("dLinks").innerHTML =
        module.links.map(item => `<a href="${item[1]}">${escapeHtml(item[0])} →</a>`).join("");

    buildToc(module);
    readerContent.scrollTop = 0;
    document.getElementById("readerProgress").style.width = "0%";
    dialog.showModal();
}

document.querySelectorAll(".open-module").forEach(button => {
    button.addEventListener("click", () => {
        openModule(button.closest(".module-card").dataset.id);
    });
});

dialog.querySelector(".close").addEventListener("click", () => dialog.close());
dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
});

readerContent.addEventListener("scroll", () => {
    const scrollable = readerContent.scrollHeight - readerContent.clientHeight;
    const percent = scrollable > 0
        ? Math.min(100, readerContent.scrollTop / scrollable * 100)
        : 100;
    document.getElementById("readerProgress").style.width = `${percent}%`;
});

// Existing propulsion lab
const propulsion = {
    chemical: ["Very high", "Medium", "Launch and major burns", "Chemical rockets provide the high thrust needed to leave a planet or perform short, powerful manoeuvres."],
    ion: ["Very low", "Very high", "Long robotic missions", "Ion engines accelerate a small propellant flow to enormous exhaust speed and operate continuously for months or years."],
    hall: ["Low", "Very high", "Satellite orbit raising", "Hall thrusters balance efficiency and practical thrust for many spacecraft operations."],
    nuclear: ["High", "High", "Fast deep-space transfer", "Nuclear thermal propulsion would heat lightweight propellant in a reactor, potentially shortening interplanetary travel."],
    sail: ["Extremely low", "No onboard propellant", "Very long missions", "Solar sails exchange momentum with sunlight and can accelerate gradually without carrying reaction mass."],
};

function updatePropulsion() {
    const type = propulsionType.value;
    const values = propulsion[type];
    plume.className = `plume ${type}`;
    thrustMetric.textContent = values[0];
    efficiencyMetric.textContent = values[1];
    missionMetric.textContent = values[2];
    labExplanation.textContent =
        `${values[3]} Selected mission-duration emphasis: ${duration.value}%.`;
}

propulsionType.addEventListener("input", updatePropulsion);
duration.addEventListener("input", updatePropulsion);
updatePropulsion();

const cycles = {
    gas: ["Gas-generator cycle", "A small fraction of propellant burns in a gas generator to power turbopumps. Turbine exhaust is dumped separately.", ["Open cycle", "Robust", "Moderate efficiency"]],
    staged: ["Staged-combustion cycle", "A preburner powers the turbines and its exhaust then enters the main chamber, retaining more propellant energy.", ["Closed cycle", "High pressure", "High efficiency"]],
    expander: ["Expander cycle", "Fuel heated in chamber cooling passages expands through the turbine before entering the main chamber.", ["Clean operation", "Restartable", "Upper stages"]],
    pressure: ["Pressure-fed system", "High-pressure tank gas pushes propellant into the chamber without turbopumps.", ["Simple", "Heavy tanks", "Reliable"]],
};

document.querySelectorAll("[data-cycle]").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelectorAll("[data-cycle]")
            .forEach(item => item.classList.remove("active"));
        button.classList.add("active");

        const cycle = cycles[button.dataset.cycle];
        cycleTitle.textContent = cycle[0];
        cycleText.textContent = cycle[1];
        cycleTags.innerHTML =
            cycle[2].map(item => `<span>${item}</span>`).join("");
    });
});
document.querySelector('[data-cycle="gas"]').click();

const plans = {
    "Low Earth orbit": "Direct launch into parking orbit, followed by phasing or rendezvous manoeuvres as required.",
    Moon: "Launch to parking orbit, perform trans-lunar injection, coast, then brake into lunar orbit or descend.",
    Mars: "Wait for a favourable launch window, use a heliocentric transfer and plan entry or orbital insertion months later.",
    "Outer planets": "Use high-energy launch and often planetary gravity assists; efficient electric propulsion may support long cruise operations.",
    Asteroid: "Match the target's heliocentric orbit carefully; low-thrust propulsion can be valuable for rendezvous and sample return.",
};

planMission.addEventListener("click", () => {
    missionRecommendation.innerHTML = `
        <strong>Recommended starting architecture</strong>
        <p>${plans[destination.value]} Priority: ${priority.value}. The final design must compare delta-v, flight time, payload, power, thermal limits and communication geometry.</p>
    `;
});
planMission.click();
applyFilters();
