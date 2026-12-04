(() => {
  const $ = (s) => document.querySelector(s);
  const PLAY = { en: "Play the sequence", fr: "Lire la séquence" }, PAUSE = { en: "Pause the sequence", fr: "Mettre la séquence en pause" };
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
    playBtn.setAttribute("aria-label", Lang.say(playing ? PAUSE : PLAY));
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

  Lang.on(drawTitles); // the titles are redrawn with each language
  Lang.on(labelPlay); // its label follows the language

  /* ============ Mobile dock: once the hero's call has gone, until the install section shows ============ */
  const dock = $("#dock"); let heroSeen = true, callSeen = false;
  const syncDock = () => dock.toggleAttribute("data-show", !heroSeen && !callSeen);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => { heroSeen = e.isIntersecting; syncDock(); }).observe($("#hero-cta"));
    new IntersectionObserver(([e]) => { callSeen = e.isIntersecting; syncDock(); }).observe($("#install"));
  }

  // A query for still frames (checks, screenshots): ?shot=3 shows that shot, paused at its end, over the scene held still.
  const shot = Number(new URLSearchParams(location.search).get("shot") || 0);
  if (shot >= 1 && shot <= 8) { document.documentElement.dataset.curtain = "still"; userPaused = true; t = START[shot - 1] + DUR[shot - 1] - .01; show(shot - 1); stage.classList.add("is-still"); paint(); }
})();
