(() => {
  const $ = (s) => document.querySelector(s);
  const PLAY = { en: "Play the video", fr: "Lire la vidéo" }, PAUSE = { en: "Pause the video", fr: "Mettre la vidéo en pause" };
  /* ============ The film ============ */
  // Where each shot starts, in seconds, and the film's length: written by site/tools/video/tourner.mjs from the film; build.py checks them
  // against the cues of the film's two caption files.
  const START = [0, 11.6, 24.9, 31.8, 36.8, 46.4, 51.4];
  const TOTAL = 57.4;
  const player = $("#seq"), stage = $("#stage"), video = $("#video");
  const chapters = [...document.querySelectorAll("[data-ch]")], playBtn = $("#play"), timeEl = $("#time");
  const still = matchMedia("(prefers-reduced-motion: reduce)");
  let shot = -1, userPaused = false, inView = false;
  chapters.forEach((b, i) => { b.parentElement.style.flex = String((START[i + 1] ?? TOTAL) - START[i]); });

  const clock = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  const shotAt = (s) => { let n = 0; while (n < START.length - 1 && s >= START[n + 1]) n++; return n; };
  const paint = () => {
    const t = video.currentTime || 0, n = shotAt(t);
    if (n !== shot) { shot = n; player.dataset.shot = String(n + 1); chapters.forEach((b, i) => b.setAttribute("aria-current", String(i === n))); }
    chapters.forEach((b, i) => { const end = START[i + 1] ?? TOTAL; b.style.setProperty("--f", t >= end ? 1 : t <= START[i] ? 0 : (t - START[i]) / (end - START[i])); });
    timeEl.textContent = `${clock(t)} / ${clock(TOTAL)}`;
  };
  const frame = () => { paint(); if (!video.paused) requestAnimationFrame(frame); };
  const labelPlay = () => {
    const playing = !video.paused;
    playBtn.setAttribute("aria-pressed", String(playing));
    playBtn.setAttribute("aria-label", Lang.say(playing ? PAUSE : PLAY));
  };
  video.addEventListener("play", () => { labelPlay(); requestAnimationFrame(frame); });
  video.addEventListener("pause", labelPlay);
  video.addEventListener("seeked", paint);
  const play = () => { video.play().catch(() => {}); };
  const toggle = () => { if (video.paused) { userPaused = false; play(); } else { userPaused = true; video.pause(); } };
  playBtn.addEventListener("click", toggle);
  stage.addEventListener("click", toggle); // the film itself plays and pauses too, as players do; the button stays the keyboard's way
  chapters.forEach((b, i) => b.addEventListener("click", () => {
    video.currentTime = START[i] + .01; paint();
    if (!still.matches) { userPaused = false; play(); }
  }));
  // It plays only when seen, never by itself under reduced motion, and stops when the tab is hidden.
  const autoplay = () => { if (inView && !userPaused && !still.matches && !document.hidden) play(); else if (!video.paused && (!inView || document.hidden)) video.pause(); };
  if ("IntersectionObserver" in window) new IntersectionObserver(([e]) => { inView = e.intersectionRatio >= .4; autoplay(); }, { threshold: [0, .4, .8] }).observe(stage);
  document.addEventListener("visibilitychange", autoplay);
  // The film of the page's language: the same files, -en or -fr. Nothing of it loads (preload="none") until the language is known, so a
  // French page never fetches the English film first; then its first data is asked for once (`ready`), and a change of language reloads it.
  let ready = false;
  const filmOf = () => {
    const l = Lang.now(), source = video.querySelector("source"), track = video.querySelector("track");
    if (source.getAttribute("src").includes(`-${l}.`)) return;
    const t = video.currentTime, was = !video.paused;
    for (const el of [video, ...video.children]) for (const a of ["src", "poster"]) if (el.hasAttribute(a)) el.setAttribute(a, el.getAttribute(a).replace(/-(?:en|fr)\./, `-${l}.`));
    track.srclang = l; track.label = l === "fr" ? "Français" : "English";
    if (!ready) return;
    video.addEventListener("loadedmetadata", () => { if (t) video.currentTime = t; if (was) play(); }, { once: true });
    video.load();
  };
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
  Lang.on(filmOf); // the film follows the language
  Lang.on(labelPlay); // its label too
  ready = true;
  video.preload = "metadata";
  video.load();

  /* ============ Mobile dock: once the hero's call has gone, until the install section shows ============ */
  const dock = $("#dock"); let heroSeen = true, callSeen = false;
  const syncDock = () => dock.toggleAttribute("data-show", !heroSeen && !callSeen);
  if ("IntersectionObserver" in window) {
    new IntersectionObserver(([e]) => { heroSeen = e.isIntersecting; syncDock(); }).observe($("#hero-cta"));
    new IntersectionObserver(([e]) => { callSeen = e.isIntersecting; syncDock(); }).observe($("#install"));
  }

  // A query for still frames (checks, screenshots): ?shot=3 shows that shot, paused in its middle, over the scene held still.
  const asked = Number(new URLSearchParams(location.search).get("shot") || 0);
  if (asked >= 1 && asked <= START.length) {
    document.documentElement.dataset.curtain = "still"; userPaused = true;
    const seek = () => { video.currentTime = (START[asked - 1] + (START[asked] ?? TOTAL)) / 2; paint(); };
    if (video.readyState >= 1) seek(); else video.addEventListener("loadedmetadata", seek, { once: true });
  }
})();
