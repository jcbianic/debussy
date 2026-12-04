(() => {
  const $ = (s) => document.querySelector(s);
  const NB = " "; // French spacing: a narrow no-break space before ; : ! ? and inside « »

  /* French. English is the page as written and is read back from the DOM, so it lives in one place. */
  const FR = {
    // en-tête
    skip: "Aller au contenu", brand_home: "Debussy, retour en haut", lang_label: "Langue",
    cta_top: "Installer",

    // héro
    h1a: "Concentrez votre attention",
    h1b: "sur ce qui compte.",
    promise: "Dirigez une équipe d’agents de code. Ne répondez qu’aux questions qui ont besoin de vous.",
    lede: "Debussy est open source (<span class=\"nw\">Apache-2.0</span>). Les agents avancent par petites étapes que vous relisez une à une. Il tourne sur votre machine.",
    by: "Fait par Jean-Christophe Bianic. C’est l’outil avec lequel je dirige mes propres agents.",
    cta_install: "Installer",
    cta_gh: "Voir sur GitHub",
    fine: "Pour les développeurs qui font déjà tourner des agents de code tous les jours. macOS et Linux.",

    // séquence : légendes (modifiées)
    seq_title: "Debussy en huit séquences",
    cap1: "Ce qui attend votre décision",
    cap2: "Entre deux décisions, les agents produisent",
    cap3: "La question arrive avec ses options et sa recommandation",
    cap4: "Chaque étape se relit",
    cap5: "Vous réglez le rythme de consommation du quota",
    cap6: "Le point de décision s’écrit dans le fichier du board",
    cap7: "Une leçon entre par une PR que vous fusionnez",
    cap8: "Installer",
    // séquence : maquettes d'écran (inchangées)
    cr1: "Accueil", cr2: "Board · api", cr3: "Carte 41", cr4: "Carte 41 · traces", cr5: "Carte 41 · coût", cr6: "boards/k7m2qx.toml", cr7: "Agent · développeur",
    sh1: "À vous", h_r1: "5 en cours", h_y2: "À vous~: 2", h_r2: "3 en cours", h_y0: "À vous~: 0", h_r3: "1 en cours", h_y1: "À vous~: 1",
    b_c1: "Cadrage", b_c2: "Construction", b_c3: "Livraison", b_t1: "Réécrire l’export CSV", b_s0: "Cadrage",
    b_t2: "Paginer /events", b_s1: "Plan", b_s2: "Revue", b_s3: "Atterrissage",
    b_t3: "Relancer les webhooks", b_s4: "Implémentation", b_t4: "Cache des sessions", b_s5: "Preuve", b_s6: "Livrée", b_t5: "Passer à Postgres 17",
    q_card: "Carte 41", q_l1: "cadrage déposé", q_l2: "plan en cours", q_l3: "question pour vous",
    q_from: "L’architecte demande", q_t: "Paginer /events~: curseur ou offset~?", q_why: "Des événements arrivent pendant qu’un client les lit.",
    q_o1: "Curseur", q_rec: "recommandé", q_o2: "Offset", q_o3: "Les deux",
    q_yes: "Répondre", q_batch: "3 questions · répondre en lot", q_ans: "Réponse~: curseur. Il reste 2 questions.",
    t_dag: "Graphe de travail", d1: "cadrage", d3: "build-plan", d5: "revue", d6: "démo",
    tl1: "architecte · cadrage déposé", tl2: "vous · décision", tl3: "développeur · PR ouverte", tl4: "reviewer · revue déposée", tl5: "prover · démo déposée",
    c_h: "Coût de la carte 41", c_by: "par intervenant", c_a1: "architecte", c_a2: "développeur", c_a3: "reviewer", c_a4: "prover",
    c_w5: "Fenêtre de 5~h", c_ww: "Semaine", c_pace: "Rythme", c_target: "Suivre la cible",
    f_repo: "dans le dépôt de votre instance", f_l1: "\"À valider\"", f_l2: "\"Atterrissage\"", f_cy: "Le cycle du board",
    f_s1: "Revue", f_s2: "Preuve", f_s3: "À valider", f_s4: "Atterrissage", f_you: "vous décidez",
    a_h: "Versions · développeur", a_cost: "coût par carte", a_runs: "runs pour résoudre", a_learn: "Apprendre de ses missions",
    a_among: "Les missions à relire", a_many: "Combien", a_hint: "les plus récentes, de 1 à 100", a_open: "Ouvrir",
    a_pr: "PR · le fichier de l’agent · leçons de 3 missions", a_merge: "à fusionner par vous",
    e_t: "Ne répondez qu’aux questions qui ont besoin de vous.",
    tag: "Aperçu simulé · exemples illustratifs", speed: "Accéléré",
    play_label: "Lire la séquence",
    ch1: "Séquence 1~: ce qui est à vous", ch2: "Séquence 2~: le board", ch3: "Séquence 3~: une question", ch4: "Séquence 4~: les traces",
    ch5: "Séquence 5~: le quota", ch6: "Séquence 6~: le fichier du board", ch7: "Séquence 7~: apprendre", ch8: "Séquence 8~: la fin",
    note: "Aperçu construit pour cette page~; les exemples sont illustratifs. La séquence 2 est accélérée.",

    // quatre preuves
    p1h: "Des questions prêtes à recevoir une réponse",
    p1a: "Quand un agent a besoin de vous, il demande. La question arrive avec ses options et celle qu’il recommande.",
    p1b: "Répondez à plusieurs questions d’un coup~: les réponses repartent en lot.",
    p2h: "Vous choisissez où vous décidez",
    p2a: "Les points de décision s’écrivent dans le fichier du board, dans le dépôt de votre instance.",
    p2b: "Un agent peut demander une décision. Il ne la prend jamais.",
    p3h: "Un agent n’apprend que si vous le demandez",
    p3a: "Un agent n’apprend que si vous le lui demandez. Il relit ses missions passées et propose une modification de son propre fichier.",
    p3b: "La modification arrive en pull request. Vous la fusionnez, ou non.",
    p4h: "Vous réglez le rythme de votre quota",
    p4a: "Choisissez de suivre une cible ou de tout brûler~: Debussy retient ce qui démarrerait quand la fenêtre suivie dépasse sa cible.",
    p4b: "Suivez la fenêtre de 5~heures ou celle de 7~jours.",

    // avant d'installer
    needs_h: "Avant d’installer.",
    n1: "macOS ou Linux. Windows n’est pas pris en charge~: l’installeur s’arrête.",
    n2: "Node 22 avec pnpm, et git.",
    n3: ", installé et connecté à votre compte. <code>debussy start</code> refuse de tourner sans lui.",
    n4: "Debussy installe <code>uv</code> à votre place s’il manque.",
    n5: "Votre code va là où vos agents l’envoient déjà. Debussy ne garde aucun jeton de compte de vos agents.",
    n6: "La console écoute sur <code>127.0.0.1</code> par défaut. Debussy n’a pas de télémétrie~: il n’y en a pas dans le code.",
    n7: "La console parle anglais et français.",

    // installer
    install_h: "Installer.",
    copy: "Copier",
    p_h: "Faites-le installer par votre agent",
    p_n: "Collez-le dans une session de votre agent de code. Il vérifie les prérequis, vous demande avant d’en installer un et avant de créer l’instance, puis vous rend la main~: <code>debussy start</code> se lance dans votre propre terminal, où vous choisissez votre login et votre mot de passe. Le prompt est en anglais~; votre agent vous répond en français.",
    byhand: "Ou à la main",
    s1h: "Installer la commande <code>debussy</code>",
    s1n: "Elle installe la commande <code>debussy</code>, et dit ce qui manque encore parmi les prérequis ci-dessus.",
    s2h: "Lancer une nouvelle instance",
    s2n: "Le premier <code>start</code> construit la console, puis affiche son lien~: ouvrez-le.",
    call_readme: "Lire le README",
    foot: "Apache-2.0 · Debussy est le nom de ce projet~; la licence ne le concède pas.",
  };
  /* What changes as the page lives, in both languages. */
  const LIVE = {
    en: { meta: document.querySelector("meta[name=description]").content, play: "Play the sequence", pause: "Pause the sequence", copied: "Copied", selected: "Selected", command_copied_sr: "Command copied.", command_selected_sr: "Command selected: copy it with your keyboard.", prompt_copied_sr: "Prompt copied.", prompt_selected_sr: "Prompt selected: copy it with your keyboard." },
    fr: { meta: "Debussy permet à une personne de diriger une équipe d’agents de code et de ne répondre qu’aux questions qui ont besoin d’elle. Open source, Apache-2.0.", play: "Lire la séquence", pause: "Mettre la séquence en pause", copied: "Copié", selected: "Sélectionné", selected_command: "Sélectionnée", command_copied_sr: "Commande copiée.", command_selected_sr: "Commande sélectionnée~: copiez-la au clavier.", prompt_copied_sr: "Prompt copié.", prompt_selected_sr: "Prompt sélectionné~: copiez-le au clavier." },
  };
  const fr = (s) => s.replace(/~/g, NB);

  const textNodes = [...document.querySelectorAll("[data-t]")];
  const attrNodes = [...document.querySelectorAll("[data-ta]")].map((n) => [n, ...n.dataset.ta.split(":")]);
  const EN = {};
  textNodes.forEach((n) => { EN[n.dataset.t] ??= n.innerHTML; });
  attrNodes.forEach(([n, attr, key]) => { EN[key] ??= n.getAttribute(attr); });
  let lang = "en";
  const live = (k) => fr(LIVE[lang][k]);

  /* ============ The sequence ============ */
  const DUR = [5, 6, 8, 7, 5, 6, 6, 3];
  const START = DUR.map((_, i) => DUR.slice(0, i).reduce((a, b) => a + b, 0));
  const TOTAL = DUR.reduce((a, b) => a + b, 0);
  const stage = $("#stage"), scenes = [...stage.querySelectorAll(".scene")];
  const chapters = [...document.querySelectorAll("[data-ch]")], playBtn = $("#play"), timeEl = $("#time");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let t = 0, scene = 0, playing = false, userPaused = false, inView = false, last = null;

  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const show = (n) => {
    scenes.forEach((s) => s.classList.remove("on"));
    void stage.offsetWidth; // restart what moves inside the scene
    scenes[n].classList.add("on");
    stage.dataset.scene = String(n + 1); scene = n;
    chapters.forEach((b, i) => b.setAttribute("aria-current", String(i === n)));
  };
  const paint = () => {
    chapters.forEach((b, i) => b.style.setProperty("--f", i < scene ? 1 : i > scene ? 0 : Math.min(1, (t - START[i]) / DUR[i])));
    timeEl.textContent = `${clock(t)} / ${clock(TOTAL)}`;
  };
  const sceneAt = (s) => { let n = 0; while (n < DUR.length - 1 && s >= START[n + 1]) n++; return n; };
  const frame = (ts) => {
    if (!playing) { last = null; return; }
    if (last !== null) {
      t += (ts - last) / 1000;
      if (t >= TOTAL) t = 0;
      const n = sceneAt(t);
      if (n !== scene) show(n);
    }
    last = ts; paint(); requestAnimationFrame(frame);
  };
  const labelPlay = () => {
    playBtn.setAttribute("aria-pressed", String(playing));
    playBtn.setAttribute("aria-label", live(playing ? "pause" : "play"));
  };
  const play = () => { if (playing) return; playing = true; stage.removeAttribute("data-paused"); labelPlay(); requestAnimationFrame(frame); };
  const pause = () => { playing = false; stage.setAttribute("data-paused", ""); labelPlay(); };
  playBtn.addEventListener("click", () => { if (playing) { userPaused = true; pause(); } else { userPaused = false; play(); } });
  chapters.forEach((b, i) => b.addEventListener("click", () => {
    t = START[i]; show(i); paint();
    if (!still.matches) { userPaused = false; play(); }
  }));
  // It plays only when seen, never under reduced motion unless asked, and stops when the tab is hidden.
  const autoplay = () => { if (inView && !userPaused && !still.matches && !document.hidden) play(); else if (playing && (!inView || document.hidden)) pause(); };
  stage.setAttribute("data-paused", "");
  // Under reduced motion each shot shows its finished state (the still-frame mode) instead of entrances frozen at their start.
  const syncStill = () => stage.classList.toggle("is-still", still.matches || new URLSearchParams(location.search).has("shot"));
  syncStill(); still.addEventListener("change", syncStill);
  if ("IntersectionObserver" in window) new IntersectionObserver(([e]) => { inView = e.intersectionRatio >= .4; autoplay(); }, { threshold: [0, .4, .8] }).observe(stage);
  document.addEventListener("visibilitychange", autoplay);
  paint();

  /* ============ Pixel titles: a text drawn in the curtain's letters, word by word (the build draws the English) ============ */
  const GLYPHS = {{GLYPHS}};
  const pixelWord = (word) => {
    let x = 0, d = "";
    for (const c of word.toLowerCase()) {
      const g = GLYPHS[c];
      if (!g) return null;
      const w = g[0].length;
      g.forEach((row, y) => { let i = 0; while (i < w) { if (row[i] !== "#") { i++; continue; } let n = 1; while (i + n < w && row[i + n] === "#") n++; d += `M${x + i} ${y}.5h${n}`; i += n; } });
      x += w + 1;
    }
    return `<svg class="pxw" viewBox="0 0 ${x - 1} 8" style="--w:${x - 1}"><path d="${d}"/></svg>`;
  };
  // A word the letters cannot write leaves its title as text.
  const drawTitles = () => document.querySelectorAll(".pxt").forEach((host) => {
    const words = host.firstElementChild.textContent.trim().split(/\s+/).map(pixelWord);
    const drawn = words.every(Boolean);
    host.lastElementChild.innerHTML = drawn ? words.join("") : "";
    host.firstElementChild.classList.toggle("sr-only", drawn);
  });

  /* ============ Language ============ */
  const setLang = (l) => {
    lang = l === "fr" ? "fr" : "en";
    const dict = lang === "fr" ? FR : EN;
    textNodes.forEach((n) => { const v = dict[n.dataset.t] ?? EN[n.dataset.t]; n.innerHTML = lang === "fr" ? fr(v) : v; });
    attrNodes.forEach(([n, attr, key]) => { const v = dict[key] ?? EN[key]; n.setAttribute(attr, lang === "fr" ? fr(v) : v); });
    document.documentElement.lang = lang;
    drawTitles();
    document.querySelectorAll("[data-lang]").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.lang === lang)));
    document.querySelector("meta[name=description]").setAttribute("content", live("meta"));
    labelPlay();
    try { localStorage.setItem("debussy-lang", lang); } catch {}
  };
  document.querySelectorAll("[data-lang]").forEach((b) => b.addEventListener("click", () => setLang(b.dataset.lang)));

  /* ============ Mobile dock: once the hero's call has gone, until the install section shows ============ */
  const dock = $("#dock"); let heroSeen = true, callSeen = false;
  const syncDock = () => dock.toggleAttribute("data-show", !heroSeen && !callSeen);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => { heroSeen = e.isIntersecting; syncDock(); }).observe($("#hero-cta"));
    new IntersectionObserver(([e]) => { callSeen = e.isIntersecting; syncDock(); }).observe($("#install"));
  }

  /* ============ Commands: copy one, or select it where the clipboard is refused ============ */
  const copyStatus = $("#copy-status");
  document.querySelectorAll("[data-copy]").forEach((btn) => {
    const label = btn.querySelector("[data-t]"), block = document.getElementById(btn.dataset.copy), what = btn.dataset.what;
    const text = () => [...block.querySelectorAll("code")].map((c) => c.textContent).join("\n");
    let timer = 0;
    const flag = (k) => {
      label.textContent = fr(LIVE[lang][`${k}_${what}`] ?? LIVE[lang][k]); copyStatus.textContent = live(`${what}_${k}_sr`); btn.toggleAttribute("data-done", k === "copied");
      clearTimeout(timer);
      timer = setTimeout(() => { label.innerHTML = lang === "fr" ? fr(FR.copy) : EN.copy; btn.removeAttribute("data-done"); copyStatus.textContent = ""; }, 2200);
    };
    btn.addEventListener("click", async () => {
      try { await navigator.clipboard.writeText(text()); flag("copied"); }
      catch { getSelection().selectAllChildren(block); flag("selected"); }
    });
  });

  /* ============ Start: ?lang= or #fr, then the last choice, then the browser ============ */
  const asked = new URLSearchParams(location.search).get("lang") || (location.hash === "#fr" ? "fr" : location.hash === "#en" ? "en" : null);
  let stored = null; try { stored = localStorage.getItem("debussy-lang"); } catch {}
  const browser = (navigator.languages || [navigator.language]).some((l) => /^fr\b/i.test(l || "")) ? "fr" : "en";
  setLang(asked || stored || browser);
  // A query for still frames (checks, screenshots): ?shot=3 shows that shot, paused at its end, over the scene held still.
  const shot = Number(new URLSearchParams(location.search).get("shot") || 0);
  if (shot >= 1 && shot <= 8) { document.documentElement.dataset.curtain = "still"; userPaused = true; t = START[shot - 1] + DUR[shot - 1] - .01; show(shot - 1); stage.classList.add("is-still"); paint(); }
})();
