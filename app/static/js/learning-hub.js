const topics = JSON.parse(
    document.getElementById("learningData").textContent
);
const topicById = new Map(topics.map(topic => [topic.id, topic]));
const dialog = document.getElementById("topicDialog");

document.querySelectorAll("[data-scroll]").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelector(button.dataset.scroll)?.scrollIntoView({
            behavior: "smooth",
        });
    });
});

document.querySelectorAll(".mode-buttons button").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelectorAll(".mode-buttons button")
            .forEach(item => item.classList.remove("active"));
        button.classList.add("active");

        const mode = button.dataset.mode;
        document.body.dataset.mode = mode === "all" ? "" : mode;
        applyTopicFilters();
    });
});

const search = document.getElementById("topicSearch");
const category = document.getElementById("categoryFilter");
const cards = [...document.querySelectorAll(".topic-card")];

const PAGE_SIZE = 24;
let shownLimit = PAGE_SIZE;
const showMore = document.getElementById("showMoreTopics");
const chips = [...document.querySelectorAll(".cat-chip")];

function applyTopicFilters(resetPaging = true) {
    if (resetPaging) shownLimit = PAGE_SIZE;
    const query = search.value.trim().toLowerCase();
    const selectedCategory = category.value;
    const mode = document.body.dataset.mode || "all";
    let matched = 0;

    cards.forEach(card => {
        const matchesSearch =
            !query || card.dataset.search.includes(query);
        const matchesCategory =
            !selectedCategory ||
            card.dataset.category === selectedCategory;
        const matchesMode =
            mode === "all" ||
            (mode === "story" && card.dataset.audience === "Beginner") ||
            (mode === "explorer" && card.dataset.audience === "Explorer");

        const show = matchesSearch && matchesCategory && matchesMode;
        if (show) matched += 1;
        // show matching lessons a page at a time
        card.hidden = !show || matched > shownLimit;
    });

    chips.forEach(chip => chip.classList.toggle("active", chip.dataset.cat === selectedCategory));
    document.getElementById("topicCount").textContent = matched;
    document.getElementById("noTopics").hidden = matched !== 0;
    showMore.hidden = matched <= shownLimit;
    showMore.textContent = `Show more lessons (${matched - shownLimit} left)`;
}

chips.forEach(chip => chip.addEventListener("click", () => {
    category.value = chip.dataset.cat;
    applyTopicFilters();
}));
showMore.addEventListener("click", () => {
    shownLimit += PAGE_SIZE;
    applyTopicFilters(false);
});
applyTopicFilters();

search.addEventListener("input", applyTopicFilters);
category.addEventListener("input", applyTopicFilters);

function openTopic(topicId) {
    const topic = topicById.get(topicId);
    if (!topic) return;

    document.getElementById("dialogCategory").textContent = topic.category;
    document.getElementById("dialogAudience").textContent = topic.audience;
    document.getElementById("dialogTitle").textContent = topic.title;
    document.getElementById("dialogSummary").textContent = topic.summary;
    document.getElementById("dialogAnalogy").textContent = topic.analogy;
    document.getElementById("dialogExample").textContent =
        topic.real_example;
    document.getElementById("dialogDeepDive").textContent =
        topic.deep_dive;

    const sourceVisual = document
        .querySelector(`[data-topic="${topicId}"] .topic-visual`)
        ?.cloneNode(true);

    const dialogVisual = document.getElementById("dialogVisual");
    dialogVisual.innerHTML = "";
    if (sourceVisual) {
        sourceVisual.style.height = "220px";
        sourceVisual.style.background = "transparent";
        dialogVisual.appendChild(sourceVisual);
    }

    document.getElementById("dialogLinks").innerHTML =
        topic.links.map(link => (
            `<a href="${link.url}">${link.label} →</a>`
        )).join("");

    renderLessonQuiz(topic);
    history.replaceState(null, "", `?lesson=${encodeURIComponent(topic.id)}`);

    document.getElementById("deepDiveContent").hidden = true;
    document.querySelector("#toggleDeepDive b").textContent = "+";
    dialog.showModal();
}

document.querySelectorAll(".open-topic").forEach(button => {
    button.addEventListener("click", () => {
        openTopic(button.closest(".topic-card").dataset.topic);
    });
});

function renderLessonQuiz(topic) {
    const quiz = topic.quiz;
    const box = document.getElementById("dialogQuizOptions");
    const feedback = document.getElementById("dialogQuizFeedback");
    const layer = box.closest(".quiz-layer");
    layer.hidden = !quiz;
    if (!quiz) return;
    document.getElementById("dialogQuizQuestion").textContent = quiz.question;
    feedback.textContent = "";
    box.innerHTML = "";
    quiz.options.forEach((option, index) => {
        const button = document.createElement("button");
        button.type = "button";
        button.textContent = option;
        button.addEventListener("click", () => {
            box.querySelectorAll("button").forEach((b, i) => {
                b.disabled = true;
                if (i === quiz.answer) b.classList.add("correct");
            });
            if (index !== quiz.answer) button.classList.add("wrong");
            feedback.textContent = (index === quiz.answer ? "Correct! " : "Not quite. ") + quiz.explanation;
        });
        box.appendChild(button);
    });
}

dialog.addEventListener("close", () => history.replaceState(null, "", location.pathname));

// Open a lesson straight from a link such as /learning-hub?lesson=what-is-the-sun
const requestedLesson = new URLSearchParams(location.search).get("lesson");
if (requestedLesson && topicById.has(requestedLesson)) {
    setTimeout(() => openTopic(requestedLesson), 300);
}

document.querySelector(".dialog-close").addEventListener("click", () => {
    dialog.close();
});

dialog.addEventListener("click", event => {
    if (event.target === dialog) dialog.close();
});

document.getElementById("toggleDeepDive").addEventListener("click", () => {
    const content = document.getElementById("deepDiveContent");
    content.hidden = !content.hidden;
    document.querySelector("#toggleDeepDive b").textContent =
        content.hidden ? "+" : "−";
});

// Rocket builder
const partWeights = {
    boosters: 34,
    core: 38,
    upper: 20,
    payload: 8,
};
const builderChecks = [
    ...document.querySelectorAll("[data-part]"),
];

function updateBuilder() {
    let mass = 0;
    let enabledCount = 0;

    builderChecks.forEach(input => {
        const part = input.dataset.part;
        const element = document.querySelector(
            `[data-builder-part="${part}"]`
        );
        element.style.opacity = input.checked ? "1" : ".14";
        element.style.filter = input.checked ? "" : "grayscale(1)";
        if (input.checked) {
            mass += partWeights[part];
            enabledCount += 1;
        }
    });

    document.getElementById("builderMass").textContent = `${mass}%`;

    let status = "Incomplete vehicle";
    if (enabledCount === 4) status = "Ready for launch";
    else if (!document.querySelector('[data-part="payload"]').checked) {
        status = "No mission payload";
    } else if (
        !document.querySelector('[data-part="core"]').checked ||
        !document.querySelector('[data-part="upper"]').checked
    ) {
        status = "Cannot reach orbit";
    }

    document.getElementById("builderStatus").textContent = status;
}

builderChecks.forEach(input => {
    input.addEventListener("change", updateBuilder);
});

document.getElementById("launchDemo").addEventListener("click", () => {
    const complete = builderChecks.every(input => input.checked);
    const rocket = document.getElementById("builderRocket");
    const message = document.getElementById("launchMessage");

    if (!complete) {
        message.textContent =
            "The launch stack is incomplete. Reattach every required section.";
        return;
    }

    message.textContent =
        "Liftoff! Boosters help first, then empty stages would separate as the vehicle climbs.";
    rocket.classList.remove("launching");
    void rocket.offsetWidth;
    rocket.classList.add("launching");

    window.setTimeout(() => {
        rocket.classList.remove("launching");
    }, 2100);
});

// Orbit experiment
const orbitSpeed = document.getElementById("orbitSpeed");
const orbitPath = document.getElementById("orbitPath");
const orbitObject = document.getElementById("orbitObject");
const orbitLabel = document.getElementById("orbitResultLabel");
const orbitText = document.getElementById("orbitResultText");

function updateOrbit() {
    const value = Number(orbitSpeed.value);
    orbitPath.className = "orbit-path";

    if (value < 28) {
        orbitPath.classList.add("orbit-low");
        orbitObject.style.transform = "translate(93px, 52px)";
        orbitLabel.textContent = "Falls back to Earth";
        orbitText.textContent =
            "The sideways speed is too low. Gravity pulls the object down before Earth curves away enough.";
    } else if (value < 70) {
        orbitPath.classList.add("orbit-medium");
        orbitObject.style.transform = "translate(165px, -11px)";
        orbitLabel.textContent = "Stable orbit";
        orbitText.textContent =
            "Gravity bends the path at about the same rate that Earth curves away.";
    } else if (value < 88) {
        orbitPath.classList.add("orbit-high");
        orbitObject.style.transform = "translate(230px, -20px)";
        orbitLabel.textContent = "Higher elliptical orbit";
        orbitText.textContent =
            "Extra speed stretches the orbit and carries the object much farther from Earth.";
    } else {
        orbitPath.classList.add("orbit-escape");
        orbitObject.style.transform = "translate(278px, -25px)";
        orbitLabel.textContent = "Escape trajectory";
        orbitText.textContent =
            "The object has enough energy to leave Earth's gravitational neighbourhood instead of closing its path.";
    }
}

orbitSpeed.addEventListener("input", updateOrbit);
updateOrbit();

// Quiz
document.querySelectorAll("#quizAnswers button").forEach(button => {
    button.addEventListener("click", () => {
        document.querySelectorAll("#quizAnswers button")
            .forEach(item => item.classList.remove("correct", "wrong"));

        const correct = button.dataset.correct === "true";
        button.classList.add(correct ? "correct" : "wrong");

        document.getElementById("quizFeedback").textContent =
            correct
                ? "Correct! The ISS and everything inside it continuously fall around Earth together."
                : "Not quite. Gravity is still strong at ISS altitude—continuous free fall creates the floating effect.";
    });
});

document.body.dataset.mode = "";
applyTopicFilters();
