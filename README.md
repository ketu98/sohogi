---
title: Sohogi Space
emoji: 🪐
colorFrom: indigo
colorTo: purple
sdk: docker
app_port: 7860
pinned: false
short_description: Interactive space learning and intelligence platform
---

# Sohogi Space — V12 "deep-space glass"

An interactive space learning platform: FastAPI + Jinja templates + vanilla JS, with Three.js and D3 bundled locally.
Live at https://sohogi.onrender.com

**What's inside**
- **Home / Command Center**: animated orrery hero, live 3D Solar System and Moon, tonight's sky, asteroid and satellite tracking.
- **3D explorers**: full-screen Solar System, Earth (NASA Blue Marble texture, city lights, atmosphere) and Moon (NASA LRO texture).
- **Local Sky** (with "My location") and **Star Explorer**.
- **Learn Space** (12 illustrated topics) and **Space Academy** (17 multi-chapter modules, 6 tracks).
- **Ask Space**: web-researched answers with citations, from Wikipedia/DuckDuckGo evidence, written by Gemini (online) or a local Ollama model.
- **Space database**: 107 missions, 66 agencies, 174 organizations, launch vehicles, engines, spacecraft, country ecosystems and a knowledge graph.
- A space-themed splash screen (hyperspace warp) that plays once per visit; skip with a click, Esc or `?nosplash`.

## Project structure

```
app/
  main.py            builds the FastAPI app from the routers below
  core.py            shared service instances, page renderer, navigation menu
  routers/
    pages.py         every HTML page
    knowledge_api.py missions, agencies, organizations, rockets, spacecraft, learning content (JSON)
    sky_api.py       planets, Moon, stars, local sky, asteroids (JSON)
    ask_space.py     Ask Space endpoints, streaming, per-visitor hourly limit
    system.py        /health and /research-diagnostics
  services/          domain logic (astronomy, knowledge, research, ...)
  templates/
    base.html        shared layout: splash, starfield, navigation, footer
    partials/        nav, footer, splash, logo, macros, 3D explorer layout
    *.html           one template per page, all extending base.html
  static/
    css/sohogi.css   the design system (tokens, glass cards, buttons, nav, motion)
    css/*.css        page styles (database, command-center, explorer, sky, learn, academy, ask-space, splash)
    js/sohogi.js     starfield, menus, scroll reveal, number counters
    js/catalog.js    shared search/filter/sort for every catalogue page
    js/*.js          page scripts (3D scenes, sky maps, Ask Space, ...)
    vendor/          Three.js 0.174, D3 7.9, Inter / Space Grotesk / JetBrains Mono fonts
    img/textures/    Earth and Moon textures (NASA imagery via the three.js examples)
deploy/oracle/       optional self-hosting on Oracle Cloud with Ollama
render.yaml          Render free-plan blueprint (the live site)
```

## Quick start

Windows: run `configure_v11_free.bat` once, then `run_v11_free.bat`.
macOS / Linux: `./run.sh`

Manual:
```bash
python -m venv .venv
.venv/bin/pip install -r requirements-dev.txt      # Windows: .venv\Scripts\pip
cp .env.example .env
ollama pull qwen3:4b                               # only needed for Ask Space
.venv/bin/python -m uvicorn app.main:app --reload
.venv/bin/python -m pytest -q                      # run the test suite
```
Open http://127.0.0.1:8000 (API docs at `/docs`). Add `?nosplash` to any URL to skip the intro.

**Needs internet for:** Ask Space web search and the
asteroid feed (NASA NeoWs; set `NASA_API_KEY`, default `DEMO_KEY` is rate-limited). Astronomy calculations run offline.

**API notes:** `/solar-system/positions`, `/moon`, `/local-sky` and `/dashboard-data` need a `datetime` with a timezone offset
(e.g. `2026-11-29T20:00:00+05:30`); the sky endpoints also need `latitude` and `longitude`.

---

# Version history

## V8.6 — Data Sync Foundation

V8.6 adds a safe, repeatable data-ingestion architecture for the global
mission catalogue.

## What is new

- Source registry
- File/snapshot connector
- Live HTTP JSON connector
- Curated official-manifest connector
- Field normalization
- Mission-status normalization
- Deterministic and fuzzy deduplication
- Trust-level precedence
- Schema and quality validation
- Dry-run staging
- Apply only when validation passes
- Provenance tracking
- Validation and duplicate reports
- Weekly GitHub Actions validation workflow
- Knowledge quality and sync-status APIs

## Why snapshots are supported

Many agencies publish excellent official mission catalogues as HTML pages but
do not expose stable public JSON APIs. V8.6 therefore supports curated
official-source snapshots with source URLs. Agency-specific HTML parsers can
replace those snapshots later without changing the normalization, validation,
deduplication, or merge layers.

## Dry run

From the project root:

```bat
python scripts\sync_knowledge.py
```

This fetches enabled sources, normalizes records and writes reports under:

```text
app/data/reports/
```

It does not modify the production mission catalogue.

## Apply validated updates

```bat
python scripts\sync_knowledge.py --apply
```

The apply step is aborted if validation reports blocking errors.

## Limit to one source

```bat
python scripts\sync_knowledge.py --source nasa-official-snapshot
```

Multiple sources:

```bat
python scripts\sync_knowledge.py ^
  --source nasa-official-snapshot ^
  --source esa-official-snapshot
```

## APIs

```text
GET /knowledge/source-registry
GET /knowledge/sync-status
GET /knowledge/quality
GET /knowledge/sources
```

## Source configuration

Sources are declared independently under:

```text
app/data/ingestion_sources/
```

Each source selects a connector:

- `manifest`: curated official-source snapshot
- `file`: generic local JSON
- `http_json`: live structured JSON feed

## Reports

Every run generates:

```text
staging-<timestamp>.json
validation-<timestamp>.json
duplicates-<timestamp>.json
sync-<timestamp>.json
latest-sync.json
```

## Scheduled refresh

A GitHub Actions workflow is included:

```text
.github/workflows/refresh-mission-catalogue.yml
```

The weekly schedule validates sources but does not automatically commit
changes. A manually triggered workflow can apply and commit validated updates.

## Run the application

```bat
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
python -m uvicorn app.main:app --reload
```

Open:

```text
http://127.0.0.1:8000/missions-view
```


## V8.7 official-link correction

The V8.6 catalogue contained 104 mission records, but 101 of those records did
not yet have a mission-specific `official_url`. The mission-detail template
still rendered a link with an empty `href`, which appeared broken.

V8.7 resolves links in this order:

1. Verified mission URL override
2. Mission `official_url`
3. Ingestion `source_url`
4. Primary agency official website
5. Disabled "Official source unavailable" state

The UI clearly distinguishes an agency fallback from a mission-specific page.

### Inspect resolved links

```text
GET /knowledge/official-links
```

### Run the health checker

```bat
python scripts\check_official_links.py
```

or:

```bat
scripts\check-official-links.bat
```

The report is written to:

```text
app/data/reports/official-link-health.json
```

Some official sites block automated HEAD/GET requests even though they open
normally in a browser. Those links are reported as `restricted`, not
automatically marked broken.


## V8.8 launch vehicles, propulsion and payloads

V8.8 adds first-class launch-system records rather than storing launchers only
as text inside mission records.

### New pages

```text
/launch-vehicles-view
/launch-vehicles-view/{vehicle_id}
/engines-view
/engines-view/{engine_id}
```

### New APIs

```text
GET /launch-vehicles
GET /launch-vehicles/{vehicle_id}
GET /rocket-engines
GET /rocket-engines/{engine_id}
GET /mission-payloads
```

### Detailed ISRO records

- SLV-3
- PSLV
- GSLV Mk II
- LVM3
- SSLV
- Vikas
- CE-7.5
- CE-20
- PSLV solid and liquid stages
- GSLV S139 stage
- LVM3 S200 stages
- SSLV solid stages and velocity-trimming module

### Other verified launch-system records

- NASA Space Launch System
- ESA/CNES Ariane 6
- JAXA H3
- JAXA H-IIA

### Agency behaviour

Every agency page now has launch-vehicle and propulsion sections. Agencies
without a registered indigenous or agency-operated launcher display a clear
informational state rather than incorrect or empty data.

### Mission behaviour

Mission pages now attempt to resolve their recorded launcher to a detailed
launch-system profile and show payload manifests and scientific instruments
when those records are available.


## V8.9 command-center launch systems

The main dashboard now includes Launch Vehicles and Rocket Engines in both navigation areas, plus a full-width Launch Systems panel with ISRO PSLV, GSLV Mk II, LVM3 and SSLV quick cards, payload capacity, engine links and platform statistics. Dashboard typography, spacing, panel heights and large-screen layout were also revised for readability.


## V9.1 — Global Space Ecosystem Registry

V9.1 expands Sohogi beyond government agencies and launch companies into a
broader, typed space-ecosystem model.

### New entity

```text
organization
```

Organization records distinguish:

- Commercial companies
- Aerospace contractors
- Joint ventures
- Government-owned companies
- Research laboratories
- Research institutes
- Universities
- Intergovernmental research organisations
- Regulators
- Nonprofits

### New page

```text
/organizations-view
```

### New APIs

```text
GET /organizations
GET /organizations/{organization_id}
```

Filtering is available by:

```text
organization_type
role
sector
region
status
q
```

### Initial seed coverage

The first V9.1 seed includes organizations from:

- Commercial launch and reusable transportation
- Human spaceflight and commercial stations
- Lunar delivery and surface mobility
- Earth observation and radar imaging
- Satellite communications
- In-orbit servicing and debris removal
- In-space manufacturing
- Major aerospace contractors
- Research laboratories and observatories
- Universities and nonprofit ecosystem bodies
- Regulators and commercialisation organisations

The registry is intentionally extensible. It is a broad initial global seed,
not a claim that every space-related entity worldwide has already been
catalogued.


## V9.3 — Indian enabling and supporting ecosystem

Adds C-DAC and a broader classification of organizations by relationship to space:

- direct: missions, launch vehicles, spacecraft and mission operations
- supporting: manufacturing, payloads, ground systems, testing and electronics
- enabling: HPC, AI, cybersecurity, meteorology, mapping, geospatial systems and research

The Indian registry now includes Department of Space bodies, individual ISRO centres, scientific services, R&D laboratories, public-sector manufacturers, established suppliers and private NewSpace companies. New filters are available for country and space-connection level.


## V10 Global Knowledge Graph
Adds curated country ecosystem packs, country explorer, D3 knowledge graph, explicit parent relationships and APIs `/country-ecosystems` and `/knowledge-graph`. The data is a curated starter foundation, not a claim of exhaustive worldwide coverage.


## V10.1 — Interactive Space Learning Hub

V10.1 adds an educational layer designed for children, newcomers, teachers,
space enthusiasts and technically curious users.

### Page

```text
/learning-hub
```

### Initial illustrated topics

- How rockets produce thrust
- Rocket staging
- Orbital motion
- Satellites
- Moon phases
- Eclipses
- Spacecraft systems
- Astronaut microgravity
- Mars travel
- Stars
- Black holes
- Space weather

### Interaction

- Story and Explorer learning modes
- Search and category filtering
- Expandable lesson dialogs
- Simple explanation, analogy, real example and deep dive
- Interactive rocket-stage builder
- Sideways-speed orbit experiment
- Quick knowledge quiz
- Links into missions, rockets, engines, spacecraft and the knowledge graph

### APIs

```text
GET /learning-topics
GET /learning-topics/{topic_id}
```

The illustrations are local SVG and CSS visuals, allowing the learning hub to
work without depending on external image hosts. Real-world examples are linked
to the existing Sohogi mission and engineering catalogues.


## V10.2 learning-hub startup correction

V10.1 imported `LearningService` but did not create the `learning_service`
instance used by `/learning-hub` and `/learning-topics`. This caused a backend
`NameError` and an HTTP 500 response. V10.2 initializes the service during app
startup and adds a route-initialization regression test.


## V10.3 Advanced Space Academy

Open `/advanced-space-academy` for structured technical modules in astronomy, orbital mechanics, launch vehicles, propellants, engine cycles, advanced propulsion, mission design, entry and human spaceflight. Interactive propulsion, engine-cycle and mission-method labs are included. APIs: `/advanced-learning-modules` and `/advanced-learning-modules/{module_id}`.


## V10.4 — Advanced Academy Textbook Reader

The compact V10.3 module popup has been replaced by a near-full-screen
illustrated lesson reader.

Each module now contains:

- Four to seven long-form chapters
- A module-specific labelled SVG diagram
- Step-by-step process flows
- Comparison tables
- Equation and symbol explanations
- Engineering callouts
- Common misconceptions
- Real vehicle and mission examples
- Revision summaries
- A table of contents and reading-progress indicator

The content remains data-driven under:

```text
app/data/advanced_learning_modules.json
```

Additional chapters can be added without changing the template.


## V10.5 — Space Question Desk and filter correction

### Filter correction

The Foundation, Engineering and Advanced curriculum filters now work in every
supported browser. The module cards use `display:flex`, which could override
the browser's default rendering of the HTML `hidden` attribute. V10.5 includes:

```css
.module-card[hidden],
[hidden] {
    display: none !important;
}
```

The Advanced Academy stylesheet and JavaScript use a new `1.0.5` cache-busting
version.

### Space Question Desk

Page:

```text
/space-question-desk
```

API:

```text
POST /space-question
```

Request:

```json
{
  "question": "How does staged combustion work?",
  "use_ai": true
}
```

The local retrieval engine searches:

- Beginner learning topics
- Advanced textbook modules
- Missions
- Launch vehicles
- Rocket engines
- Spacecraft
- Organizations

Every response includes a confidence classification, matched Sohogi records,
official source links where present, arXiv and Google Scholar discovery links,
and YouTube search links.

### Optional Ollama enhancement

Set:

```text
SOHOGI_OLLAMA_MODEL=llama3.1:8b
```

Optionally override:

```text
SOHOGI_OLLAMA_URL=http://127.0.0.1:11434
```

When Ollama is unavailable or not configured, the system automatically uses
the local Sohogi retrieval answer.


## V10.6 — Verified cosmic knowledge and guarded retrieval

The Space Question Desk now detects both the requested entity and question
intent before accepting a result. Verified fact records are checked before
semantic lesson retrieval.

New data:

```text
app/data/verified_space_facts.json
```

New endpoint:

```text
GET /verified-space-facts
```

New advanced modules cover black holes, stellar remnants, galaxies, quasars
and exoplanet science.

The system now refuses to substitute a star answer for a black-hole question.


## V10.7 — Relationship-aware question matching

Verified facts now match the complete semantic scope of a question.

```text
Will our Sun become a black hole?
```

is classified as:

```text
entities: star + black hole
intents: future + transformation + yes/no
```

A generic black-hole definition is rejected because it does not describe the
Sun or a stellar-evolution relationship. The verified response explains the
Sun's red-giant and white-dwarf future.

The yes/no detector now checks the beginning of a sentence, preventing
"What is..." questions from being misclassified.


## V10.8 — Verified knowledge expansion

The verified fact layer now contains 39 structured records
covering:

- Stars, planets, moons and black holes
- Asteroids, comets, meteors and meteorites
- Orbits, escape velocity and geostationary satellites
- Rocket staging, thrust, propellants and engine cycles
- Ion propulsion, solar sails and gravity assists
- Mars travel and atmospheric entry
- Astronaut microgravity and spacecraft thermal control
- Solar flares and coronal mass ejections

New transparency endpoints:

```text
GET /space-knowledge-coverage
GET /space-knowledge-audit
```

The coverage endpoint summarizes entities, intents and source publishers.
The audit endpoint reports incomplete records before they can be treated as
verified knowledge.


## V10.9 — Counterfactual scenario reasoning

“What if” questions no longer use arbitrary extracted sentences. They require a
verified scenario record containing explicit assumptions, changed parameters,
immediate effects, secondary effects and unchanged factors.

The first scenario covers a perfectly circular Earth orbit and explains why
seasons remain, why Earth–Sun distance variation disappears and when the year
length remains unchanged.

Unverified counterfactuals return low confidence instead of a synthesized guess.
Local similarity retrieval is never labelled high confidence.


## V11.0 — Live Google-grounded Space Research Desk

The Space Question Desk now uses Gemini API Google Search grounding as its
primary factual answer path. The local Sohogi knowledge base is supplementary
and no longer substitutes unrelated stored content for a live factual answer.

### Required configuration

1. Get a Gemini API key from Google AI Studio.
2. Run:

```bat
configure_v11.bat
```

3. Open `.env` and set:

```text
GEMINI_API_KEY=your_key
```

4. Start the application using:

```bat
run_v11.bat
```

### Optional YouTube integration

Create a YouTube Data API key and set:

```text
YOUTUBE_API_KEY=your_key
```

Without a YouTube key, the application displays a relevant YouTube discovery
link instead of structured video cards.

### Endpoints

```text
POST /space-question
GET  /space-question-provider-status
```

Request:

```json
{
  "question": "What colour is the Sun in space and why?",
  "search_web": true,
  "include_videos": true
}
```

The response includes:

- The grounded answer
- Search queries used
- Up to ten unique grounding sources
- Authoritative-source classification
- Claim-to-source support metadata
- Confidence based on available grounding
- Related Sohogi lessons
- Relevant YouTube videos


## V11.1 — Free Search + Local Ollama

This build removes Gemini and paid search dependencies from the Space
Question Desk.

Pipeline:

```text
DuckDuckGo HTML search
  → rank up to ten results
  → read the strongest pages
  → local Ollama model
  → validate source markers
  → display answer and sources
```

### Setup

```bat
configure_v11_free.bat
```

This installs Python dependencies and downloads:

```text
qwen3:4b
```

Start the application using:

```bat
run_v11_free.bat
```

No Gemini, OpenAI, Google Search or YouTube API key is required.

The application can use another installed Ollama model by changing:

```text
SOHOGI_OLLAMA_MODEL=qwen3:8b
```

inside `.env`.


## V11.2 — Live research trace

The Question Desk now uses an NDJSON streaming endpoint:

```text
POST /space-question-stream
```

The browser receives live events for:

- Question analysis
- Local Sohogi lookup
- DuckDuckGo search
- Individual source reading
- Evidence preparation
- Ollama synthesis
- Citation validation
- Final completion

The interface also displays a concise evidence-based reasoning summary.
It intentionally does not expose raw hidden model chain-of-thought.


## V11.3 — Resilient free evidence collection

The research engine no longer requires two fully readable web pages.

Evidence is gathered from:

1. DuckDuckGo HTML search
2. DuckDuckGo Instant Answer API
3. Wikipedia MediaWiki API extracts
4. Search-result snippets
5. Existing local Sohogi lesson links

The request stops only when no usable evidence exists. A blocked web page can
still contribute its search snippet, while Wikipedia and instant-answer
sources provide additional fallback coverage.

## Copyright

© 2025–2026 Aniket Ghosh. All rights reserved. Sohogi is a vision by [Aniket Ghosh](https://aniketghosh98.netlify.app/).
The design, code and original text may not be copied or redistributed without permission.
Photos shown on the site come from Wikimedia Commons under their own licences (each links to its credit page); planet textures are from NASA.
