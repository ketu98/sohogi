const questionInput = document.getElementById("spaceQuestion");
const askButton = document.getElementById("askButton");
const answerPanel = document.getElementById("answerPanel");
const errorPanel = document.getElementById("questionError");
const searchWeb = document.getElementById("searchWeb");
const includeVideos = document.getElementById("includeVideos");
const providerStatus = document.getElementById("providerStatus");

document.querySelectorAll(".prompt-suggestions button").forEach(button => {
    button.addEventListener("click", () => {
        questionInput.value = button.textContent.trim();
        questionInput.focus();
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

function formatAnswer(text) {
    const escaped = escapeHtml(text);
    return escaped
        .split(/\n{2,}/)
        .map(block => {
            const lines = block.split("\n");
            if (lines.every(line => line.trim().startsWith("- "))) {
                return `<ul>${lines.map(
                    line => `<li>${line.trim().slice(2)}</li>`
                ).join("")}</ul>`;
            }

            return lines.map(line => {
                const trimmed = line.trim();
                if (!trimmed) return "";
                const heading = trimmed.match(
                    /^(Direct answer|Why|Important nuance|Key points|Confidence):\s*(.*)$/i
                );
                if (heading) {
                    return `<section class="answer-section">
                        <h3>${escapeHtml(heading[1])}</h3>
                        <p>${escapeHtml(heading[2])}</p>
                    </section>`;
                }
                return `<p>${trimmed}</p>`;
            }).join("");
        })
        .join("");
}

function sourceCard(source) {
    return `
        <a class="source-card"
           href="${escapeHtml(source.url)}"
           target="_blank"
           rel="noopener noreferrer">
            <div>
                <span class="source-number">${escapeHtml(source.index)}</span>
                ${source.authoritative
                    ? '<span class="authority-badge">PRIMARY / AUTHORITATIVE</span>'
                    : '<span class="web-badge">WEB SOURCE</span>'}
            </div>
            <strong>${escapeHtml(source.title)}</strong>
            <small>${escapeHtml(source.source_type)}</small>
        </a>
    `;
}

function resourceCard(item) {
    return `
        <a class="resource-link"
           href="${escapeHtml(item.url)}">
            <span>${escapeHtml(item.title)}</span>
            <small>${escapeHtml(item.description)}</small>
        </a>
    `;
}

function videoCard(video) {
    return `
        <a class="video-card"
           href="${escapeHtml(video.url)}"
           target="_blank"
           rel="noopener noreferrer">
            ${video.thumbnail
                ? `<img src="${escapeHtml(video.thumbnail)}" alt="" loading="lazy">`
                : '<div class="video-placeholder">▶</div>'}
            <div>
                <strong>${escapeHtml(video.title)}</strong>
                <span>${escapeHtml(video.channel)}</span>
                <small>${escapeHtml(video.description)}</small>
            </div>
        </a>
    `;
}

function createStreamingShell(question) {
    answerPanel.className = "answer-panel";
    answerPanel.innerHTML = `
        <header class="answer-header live-header">
            <div>
                <span class="answer-mode">Free web search + AI</span>
                <h2>${escapeHtml(question)}</h2>
            </div>
            <span class="live-badge">LIVE</span>
        </header>

        <section class="live-research-section">
            <h3>Research activity</h3>
            <div id="researchSteps" class="research-steps"></div>
        </section>

        <details class="model-notes-panel" open>
            <summary>
                Model analysis notes
                <span>LIVE</span>
            </summary>
            <div class="model-notes-warning">
                This panel shows concise progress and an evidence-based reasoning
                summary. It does not expose the model's hidden chain-of-thought.
            </div>
            <div id="modelNotes" class="model-notes">
                Waiting for the research pipeline…
            </div>
            <ol id="reasoningSummaryList"
                class="reasoning-summary-list"
                hidden></ol>
        </details>

        <section class="live-sources-section">
            <h3>Sources being collected</h3>
            <div id="liveSources" class="source-grid"></div>
        </section>

        <div id="finalAnswerSlot"></div>
    `;
}

function addResearchStep(message, stage = "") {
    const steps = document.getElementById("researchSteps");
    if (!steps) return;

    const row = document.createElement("article");
    row.className = "research-step";
    row.innerHTML = `
        <span class="step-check">✓</span>
        <div>
            <strong>${escapeHtml(stage || "Research")}</strong>
            <p>${escapeHtml(message)}</p>
        </div>
    `;
    steps.appendChild(row);
    row.scrollIntoView({ block: "nearest" });
}

function addLiveSource(source) {
    const container = document.getElementById("liveSources");
    if (!container) return;

    if (container.querySelector(`[data-source-index="${source.index}"]`)) {
        return;
    }

    const wrapper = document.createElement("div");
    wrapper.dataset.sourceIndex = source.index;
    wrapper.innerHTML = sourceCard(source);
    container.appendChild(wrapper);
}

function renderReasoningSummary(items) {
    const list = document.getElementById("reasoningSummaryList");
    const notes = document.getElementById("modelNotes");
    if (!list) return;

    const safeItems = Array.isArray(items)
        ? items.filter(Boolean)
        : [String(items || "")].filter(Boolean);

    list.innerHTML = safeItems.map(item =>
        `<li>${escapeHtml(item)}</li>`
    ).join("");
    list.hidden = safeItems.length === 0;

    if (notes && safeItems.length) {
        notes.textContent =
            "Evidence analysis completed. Review the summary below.";
    }
}

function updateModelNotes(message, append = true) {
    const notes = document.getElementById("modelNotes");
    if (!notes) return;

    if (!append) {
        notes.textContent = message;
    } else {
        const prefix = notes.textContent.includes("Waiting for")
            ? ""
            : "\n";
        notes.textContent += `${prefix}${message}`;
    }
    notes.scrollTop = notes.scrollHeight;
}

function renderFinalAnswer(data) {
    const slot = document.getElementById("finalAnswerSlot");
    if (!slot) return;

    const sources = data.grounding_sources || [];
    const queries = data.search_queries || [];
    const sohogi = data.resources?.sohogi || [];
    const videos = data.videos || [];

    slot.innerHTML = `
        <section class="final-answer-block">
            <header class="final-answer-heading">
                <div>
                    <span class="answer-mode">${escapeHtml(data.answer_mode)}</span>
                    <h3>Final grounded answer</h3>
                </div>
                <span class="confidence confidence-${escapeHtml(data.confidence)}">
                    ${escapeHtml(data.confidence)} confidence
                </span>
            </header>

            <div class="answer-text">${formatAnswer(data.answer)}</div>

            <div class="confidence-note">
                <strong>Grounding assessment:</strong>
                ${escapeHtml(data.confidence_note)}
            </div>

            <section class="reasoning-summary-card">
                <h3>How Sohogi reached this answer</h3>
                <div class="reasoning-summary-warning">
                    This is a concise summary of the evidence checks used,
                    not the model's private scratchpad.
                </div>
                <ol>
                    ${(Array.isArray(data.reasoning_summary)
                        ? data.reasoning_summary
                        : [data.reasoning_summary]
                    ).filter(Boolean).map(item =>
                        `<li>${escapeHtml(item)}</li>`
                    ).join("")}
                </ol>
            </section>

            ${queries.length ? `
                <section class="evidence-section">
                    <h3>Searches performed</h3>
                    <div class="query-chips">
                        ${queries.map(query =>
                            `<span>${escapeHtml(query)}</span>`
                        ).join("")}
                    </div>
                </section>
            ` : ""}

            ${sources.length ? `
                <section class="evidence-section">
                    <div class="section-title-row">
                        <h3>Sources used</h3>
                        <span>${sources.length} unique source(s)</span>
                    </div>
                    <div class="source-grid">
                        ${sources.map(sourceCard).join("")}
                    </div>
                </section>
            ` : ""}

            ${sohogi.length ? `
                <section class="evidence-section">
                    <h3>Continue learning in Sohogi</h3>
                    <div class="resource-list">
                        ${sohogi.map(resourceCard).join("")}
                    </div>
                </section>
            ` : ""}

            ${videos.length ? `
                <section class="evidence-section">
                    <h3>Related videos</h3>
                    <div class="video-grid">
                        ${videos.map(videoCard).join("")}
                    </div>
                </section>
            ` : ""}

            <div class="answer-disclaimer">
                ${escapeHtml(data.disclaimer)}
            </div>
        </section>
    `;
}

async function loadProviderStatus() {
    try {
        const response = await fetch("/space-question-provider-status");
        const status = await response.json();
        if (status.disabled) {
            providerStatus.classList.add("not-ready");
            providerStatus.querySelector("span:last-child").textContent = "Coming soon online";
            errorPanel.textContent = status.message;
            askButton.disabled = true;
            return;
        }
        const ready = status.ollama_ready && status.model_ready;

        providerStatus.classList.toggle("ready", ready);
        providerStatus.classList.toggle("not-ready", !ready);

        providerStatus.querySelector("span:last-child").textContent =
            ready
                ? `Free research ready · ${status.ollama_model}`
                : status.ollama_ready
                ? `Model missing · run: ollama pull ${status.ollama_model}`
                : "Ollama is not running";
    } catch {
        providerStatus.classList.add("not-ready");
        providerStatus.querySelector("span:last-child").textContent =
            "Could not read provider status";
    }
}

async function askQuestion() {
    const question = questionInput.value.trim();
    errorPanel.textContent = "";

    if (question.length < 3) {
        errorPanel.textContent =
            "Please enter a more complete space-related question.";
        questionInput.focus();
        return;
    }

    createStreamingShell(question);
    addResearchStep("Starting the research request.", "Start");

    askButton.disabled = true;
    askButton.textContent = "Researching…";

    try {
        const response = await fetch("/space-question-stream", {
            method: "POST",
            headers: {
                "Content-Type": "application/json",
            },
            body: JSON.stringify({
                question,
                search_web: searchWeb.checked,
                include_videos: includeVideos.checked,
            }),
        });

        if (!response.ok || !response.body) {
            throw new Error(
                `Streaming failed with HTTP ${response.status}.`
            );
        }

        const reader = response.body.getReader();
        const decoder = new TextDecoder();
        let buffer = "";

        while (true) {
            const { value, done } = await reader.read();
            if (done) break;

            buffer += decoder.decode(value, { stream: true });
            const lines = buffer.split("\n");
            buffer = lines.pop() || "";

            for (const rawLine of lines) {
                const line = rawLine.trim();
                if (!line) continue;

                let event;
                try {
                    event = JSON.parse(line);
                } catch {
                    continue;
                }

                if (event.type === "status") {
                    addResearchStep(event.message, event.stage);
                } else if (event.type === "source") {
                    addLiveSource(event.source);
                } else if (event.type === "model_note") {
                    updateModelNotes(event.message, false);
                } else if (event.type === "reasoning_summary") {
                    renderReasoningSummary(event.items || []);
                } else if (event.type === "complete") {
                    renderFinalAnswer(event.result);
                } else if (event.type === "error") {
                    throw new Error(event.message);
                }
            }
        }
    } catch (error) {
        errorPanel.textContent = error.message;
        updateModelNotes(
            `Research stopped: ${error.message}`,
            false,
        );
    } finally {
        askButton.disabled = false;
        askButton.textContent = "Research this question";
    }
}

askButton.addEventListener("click", askQuestion);

questionInput.addEventListener("keydown", event => {
    if ((event.ctrlKey || event.metaKey) && event.key === "Enter") {
        askQuestion();
    }
});

const initialQuestion = new URLSearchParams(location.search).get("q");
if (initialQuestion) {
    questionInput.value = initialQuestion;
}

loadProviderStatus();

// Questions sent from the home page's Ask box arrive as ?q=… and start straight away.
(() => {
    const incoming = new URLSearchParams(location.search).get("q");
    if (!incoming) return;
    const box = document.getElementById("spaceQuestion");
    box.value = incoming.slice(0, 500);
    history.replaceState(null, "", location.pathname);
    setTimeout(() => askButton.click(), 400);
})();
