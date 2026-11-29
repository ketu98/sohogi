// Shared filtering for catalogue pages (missions, agencies, rockets, engines, spacecraft, organizations).
//
// Markup contract:
//   <div data-catalog="missions">                       wraps one catalogue
//     <input data-search>                                free-text search over each card's data-search
//     <select data-filter="status">                      matches card data-status (space-separated lists allowed)
//     <select data-sort="year">                          "asc" / "desc" on the card's data-year
//     <button data-tab="era" data-value="past">          tab filter; matched with data-<tab>-groups below
//     <span data-visible-count></span>                   visible count
//     <div data-grid> ...cards with data-* ... </div>
//     <div data-empty hidden>No results</div>
(() => {
  // Tab groups: which card values count for a tab value.
  const TAB_GROUPS = {
    era: {
      past: ["completed", "failed", "cancelled", "retired", "concluded"],
      active: ["active", "operational"],
      future: ["planned", "proposed", "in-development", "development"],
    },
  };

  document.querySelectorAll("[data-catalog]").forEach((root) => {
    const grid = root.querySelector("[data-grid]");
    if (!grid) return;
    const cards = [...grid.children];
    const search = root.querySelector("[data-search]");
    const filters = [...root.querySelectorAll("[data-filter]")];
    const sort = root.querySelector("[data-sort]");
    const count = root.querySelector("[data-visible-count]");
    const empty = root.querySelector("[data-empty]");
    const tabs = {};

    root.querySelectorAll("[data-tab]").forEach((tab) => {
      tab.addEventListener("click", () => {
        root.querySelectorAll(`[data-tab="${tab.dataset.tab}"]`).forEach((t) => t.classList.toggle("active", t === tab));
        tabs[tab.dataset.tab] = tab.dataset.value;
        apply();
      });
    });

    const matchesTab = (card, name, value) => {
      if (!value) return true;
      const cardValue = card.dataset[name] || card.dataset.status || "";
      const group = TAB_GROUPS[name]?.[value];
      return group ? group.includes(cardValue) : cardValue === value;
    };

    function apply() {
      const query = (search?.value || "").toLowerCase().trim();
      const visible = [];
      for (const card of cards) {
        const ok =
          (!query || (card.dataset.search || card.textContent.toLowerCase()).includes(query)) &&
          filters.every((f) => {
            if (!f.value) return true;
            const values = (card.dataset[f.dataset.filter] || "").split(" ");
            if (f.dataset.filter === "decade") return Math.floor(Number(card.dataset.year) / 10) * 10 === Number(f.value);
            return values.includes(f.value);
          }) &&
          Object.entries(tabs).every(([name, value]) => matchesTab(card, name, value));
        card.hidden = !ok;
        if (ok) visible.push(card);
      }
      if (sort) {
        const key = sort.dataset.sort, dir = sort.value === "desc" ? -1 : 1;
        visible.sort((a, b) => (Number(a.dataset[key]) - Number(b.dataset[key])) * dir).forEach((c) => grid.appendChild(c));
      }
      if (count) count.textContent = visible.length;
      if (empty) empty.hidden = visible.length > 0;
      // cards revealed later should not stay hidden by the scroll animation
      visible.forEach((c) => c.classList.add("in"));
    }

    // Allow links like /organizations-view?country=India to pre-select a filter.
    const params = new URLSearchParams(location.search);
    let preset = false;
    filters.forEach((f) => {
      const value = params.get(f.dataset.filter);
      if (value && [...f.options].some((o) => o.value === value)) { f.value = value; preset = true; }
    });
    if (preset) apply();

    search?.addEventListener("input", apply);
    filters.forEach((f) => f.addEventListener("input", apply));
    sort?.addEventListener("input", apply);
  });
})();
