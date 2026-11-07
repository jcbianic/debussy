// Option B : le script unique ajouté au HTML natif. Sans lui, la page est l'option A.
(() => {
  const d = document;
  const openDrops = () => d.querySelectorAll("details[data-dropdown][open]");

  // Volets <details> : fermeture à Échap (focus rendu au bouton), au tap extérieur, quand le focus sort.
  d.addEventListener("keydown", (e) => {
    if (e.key !== "Escape") return;
    for (const el of openDrops()) { el.open = false; el.querySelector("summary").focus(); }
  });
  const closeOutside = (e) => { for (const el of openDrops()) if (!el.contains(e.target)) el.open = false; };
  d.addEventListener("pointerdown", closeOutside);
  d.addEventListener("focusin", closeOutside);

  // Vitrine : les cases deviennent de vrais onglets (rôles, un seul arrêt de tabulation, flèches, Début/Fin).
  const box = d.querySelector(".showcase");
  const set = box.querySelector("fieldset.tabs");
  const list = d.createElement("div");
  list.className = "tabs";
  list.setAttribute("role", "tablist");
  list.setAttribute("aria-label", "Vitrine");
  const tabs = [...set.querySelectorAll("label.tab")].map((label) => {
    const input = label.querySelector("input");
    const panel = d.getElementById(input.id.replace("t-", "p-"));
    const tab = d.createElement("button");
    tab.type = "button";
    tab.className = "tab";
    tab.id = input.id;
    tab.setAttribute("role", "tab");
    tab.setAttribute("aria-controls", panel.id);
    tab.textContent = label.textContent.trim();
    panel.setAttribute("role", "tabpanel");
    panel.setAttribute("aria-labelledby", tab.id);
    tab._on = input.checked;
    tab._panel = panel;
    list.append(tab);
    return tab;
  });
  set.replaceWith(list);
  box.dataset.enhanced = "";
  const choose = (tab, focus) => {
    for (const t of tabs) {
      const on = t === tab;
      t.setAttribute("aria-selected", String(on));
      t.tabIndex = on ? 0 : -1;
      t._panel.hidden = !on;
    }
    if (focus) tab.focus();
  };
  choose(tabs.find((t) => t._on) || tabs[0], false);
  list.addEventListener("click", (e) => { const t = e.target.closest("[role=tab]"); if (t) choose(t, false); });
  list.addEventListener("keydown", (e) => {
    const i = tabs.indexOf(e.target);
    const n = tabs.length;
    const next = { ArrowRight: (i + 1) % n, ArrowLeft: (i - 1 + n) % n, Home: 0, End: n - 1 }[e.key];
    if (next === undefined) return;
    e.preventDefault();
    choose(tabs[next], true);
  });
  // Notes de lecture : des boutons radio natifs, rien à ajouter.
})();
