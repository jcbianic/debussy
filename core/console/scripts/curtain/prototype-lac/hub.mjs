#!/usr/bin/env node
// PROTOTYPE, throwaway: three hubs drawn over the curtain, for the proposal. Illustrative data (an instance « atelier »), no gateway.
//   node hub.mjs --scene scenes/v2.svg.txt --out out/hub
import { mkdirSync, readFileSync, writeFileSync } from "node:fs";
import { chromium } from "./lib/browser.mjs";
import { pageHtml, C } from "./lib/page.mjs";
const { nameHtml } = await import(`${C}/app/utils/curtain.ts`);
const arg = (n, d) => { const i = process.argv.indexOf(`--${n}`); return i < 0 ? d : process.argv[i + 1]; };

const ICON = {
  home: ["...#...", "..###..", ".#####.", "#######", ".#...#.", ".#.#.#.", ".#.#.#."],
  plan: ["#......", "####...", "######.", "####...", "#......", "#......", "#......"],
  board: ["#######", "#.#.#.#", "#.#.#.#", "#.#.#.#", "#...#.#", "#.....#", "#######"],
  agent: ["..###..", "..###..", "...#...", ".#####.", "#.###.#", "..#.#..", "..#.#.."],
  library: ["#.##.#.", "#.##.#.", "#.##.##", "#.##.##", "#.##.##", "#.##.##", "#######"],
  watch: ["...#...", "...#...", "..#.#..", "##..#.#", ".....#.", ".....#.", "......."],
  instance: ["..#.#..", ".#####.", "##...##", ".#...#.", "##...##", ".#####.", "..#.#.."],
  back: ["..#....", ".##....", "#######", ".##....", "..#....", ".......", "......."],
  account: [".......", "..###..", "..###..", ".......", ".#####.", "#######", "......."],
};
const runs = (rows) => rows.map((r, y) => [...r].map((c, x) => (c === "#" ? `M${x} ${y}.5h1` : "")).join("")).join("");
const icon = (k) => `<svg class="hub__icon" viewBox="0 0 7 7" aria-hidden="true"><path d="${runs(ICON[k])}"/></svg>`;
// A board's pipeline: its cards by state, as the sidebar draws it, in whole pixels of the scene.
const pipe = (segs) => `<span class="hub__pipe" aria-hidden="true">${segs.map(([n, t]) => `<i class="hub__seg hub__seg--${t}" style="flex:${n}"></i>`).join("")}</span>`;
const kbd = (k) => `<span class="hub__keys">${k.split(" ").map((x) => `<kbd>${x}</kbd>`).join("")}</span>`;
const DATA = {
  name: "atelier", version: "0.42.0", here: "Refonte du paiement › Carte 128",
  boards: [
    { name: "Refonte du paiement", segs: [[3, "a"], [5, "b"], [2, "c"], [4, "d"]], note: "2 attendent" },
    { name: "Requêtes", segs: [[3, "a"], [1, "b"]], note: "3 à trier" },
    { name: "Site public", segs: [[1, "b"], [6, "d"]], note: "en pause", paused: true },
  ],
};

const BASE = `
.hub, .hub * { box-sizing: border-box; }
.hub { --hub-gap: calc(2 * var(--sk-px)); font-family: ui-monospace, "SF Mono", Menlo, Consolas, monospace; color: var(--sk-curtain-status); font-size: 13px; line-height: 1.35; }
.hub__icon { flex: none; width: calc(7 * var(--sk-px)); height: calc(7 * var(--sk-px)); shape-rendering: crispEdges; fill: none; stroke: currentColor; stroke-width: 1; }
.hub__box { background: var(--sk-curtain-night); border: var(--sk-px) solid var(--sk-curtain-haze); box-shadow: 0 0 0 var(--sk-px) var(--sk-curtain-night), 0 0 0 calc(2 * var(--sk-px)) var(--sk-curtain-haze); }
.hub__row { display: flex; align-items: center; gap: calc(3 * var(--sk-px)); padding: var(--sk-px) calc(2 * var(--sk-px)); color: var(--sk-curtain-word); text-decoration: none; white-space: nowrap; }
.hub__row b { font-weight: 600; }
.hub__row { min-width: 0; } .hub__row .hub__note { overflow: hidden; text-overflow: ellipsis; }
.hub__row .hub__note { margin-left: auto; color: var(--sk-curtain-status); font-size: 12px; }
.hub__row .hub__note--hand { color: var(--sk-curtain-accent); }
.hub__row--on { background: var(--sk-curtain-word); color: var(--sk-curtain-night); }
.hub__row--on .hub__note, .hub__row--on kbd { color: var(--sk-curtain-night); border-color: var(--sk-curtain-night); }
.hub__row--paused { opacity: .62; }
.hub__head { margin: calc(3 * var(--sk-px)) calc(2 * var(--sk-px)) var(--sk-px); font-size: 11px; letter-spacing: .08em; text-transform: uppercase; color: var(--sk-curtain-status); }
.hub__keys { display: inline-flex; gap: 3px; }
kbd { font: inherit; font-size: 11px; padding: 0 4px; border: 1px solid var(--sk-curtain-shine); color: var(--sk-curtain-status); }
.hub__pipe { display: flex; gap: 1px; width: calc(22 * var(--sk-px)); height: calc(2 * var(--sk-px)); flex: none; }
.hub__seg { display: block; height: 100%; }
.hub__seg--a { background: var(--sk-curtain-haze); } .hub__seg--b { background: var(--sk-curtain-shine); } .hub__seg--c { background: var(--sk-curtain-accent); } .hub__seg--d { background: var(--sk-curtain-moon); }
.hub__rule { height: var(--sk-px); background: var(--sk-curtain-haze); margin: calc(2 * var(--sk-px)) 0; }
.hub__meta { font-size: 12px; color: var(--sk-curtain-status); text-align: center; }
.hub__meta i { font-style: normal; color: var(--sk-curtain-word); }
.hub__cursor { width: calc(2 * var(--sk-px)); height: calc(3 * var(--sk-px)); background: currentColor; clip-path: polygon(0 0, 100% 50%, 0 100%); flex: none; }
.hub .curtain__word { justify-self: center; display: block; margin: 0 auto calc(2 * var(--sk-px)); }
`;

// A · the pause menu: one cartouche on the stage, the scene around it untouched.
const A = { css: `
.hubA { position: absolute; left: 0; right: 0; bottom: max(7vh, calc(10 * var(--sk-px))); margin: auto; width: min(calc(100vw - 32px), calc(31rem + 64 * var(--sk-px))); padding: calc(5 * var(--sk-px)) calc(5 * var(--sk-px)) calc(3 * var(--sk-px)); }
.hubA__cols { display: grid; grid-template-columns: minmax(0, 1fr) minmax(0, 1fr); column-gap: calc(5 * var(--sk-px)); }
.hubA__foot { display: flex; justify-content: center; gap: calc(6 * var(--sk-px)); margin-top: calc(2 * var(--sk-px)); font-size: 11px; color: var(--sk-curtain-status); }
@media (max-width: 700px) { .hubA__cols { grid-template-columns: 1fr; } .hubA { bottom: 12px; } .hubA__foot span:nth-child(n+2) { display: none; } }
`, body: `<nav class="hub hubA hub__box" aria-label="Le lac">
${nameHtml(DATA.name)}
<p class="hub__meta" style="margin:0">propulsé par Debussy v${DATA.version} · <i>4 sessions</i> au travail · machine au calme</p>
<div class="hub__rule"></div>
<a class="hub__row hub__row--on" href="#"><span class="hub__cursor"></span>${icon("back")}<b>Reprendre</b><span class="hub__note">${DATA.here}</span>${kbd("Échap")}</a>
<div class="hubA__cols"><div>
<p class="hub__head">Aller</p>
<a class="hub__row" href="#">${icon("home")}Accueil<span class="hub__note hub__note--hand">3 à votre main</span>${kbd("g h")}</a>
<a class="hub__row" href="#">${icon("plan")}Planification<span class="hub__note">2 à trier</span>${kbd("g p")}</a>
<p class="hub__head">Boards</p>
${DATA.boards.map((b) => `<a class="hub__row${b.paused ? " hub__row--paused" : ""}" href="#">${icon("board")}${b.name}<span class="hub__note">${b.note}</span></a>`).join("")}
</div><div>
<p class="hub__head">Opération</p>
<a class="hub__row" href="#">${icon("agent")}Agents<span class="hub__note">7</span>${kbd("g a")}</a>
<a class="hub__row" href="#">${icon("library")}Bibliothèque${kbd("g l")}</a>
<a class="hub__row" href="#">${icon("watch")}Observabilité<span class="hub__note">4 en cours</span>${kbd("g o")}</a>
<a class="hub__row" href="#">${icon("instance")}Instance${kbd("g i")}</a>
<a class="hub__row" href="#">${icon("account")}Compte</a>
</div></div>
<div class="hub__rule"></div>
<div class="hubA__foot"><span>↑ ↓ choisir · ↵ aller</span><span>Clair de lune — Debussy</span></div>
</nav>` };

// B · the inhabited lake: each destination hangs on a thing of the scene (world pixels), a legend of keys underneath.
const pin = (x, y, side, html, on = false, end = false) => `<a class="hubB__pin hubB__pin--${side}${on ? " hubB__pin--on" : ""}${end ? " hubB__pin--end" : ""}" href="#" style="--x:${x};--y:${y}"><span class="hubB__tag hub__box">${html}</span></a>`;
const B = { css: `
.hubB__pin { position: absolute; left: calc(var(--x) * var(--sk-px)); top: calc(var(--y) * var(--sk-px)); width: 0; height: 0; text-decoration: none; color: var(--sk-curtain-word); }
.hubB__pin::before { content: ""; position: absolute; left: calc(-1 * var(--sk-px)); top: calc(-1 * var(--sk-px)); width: calc(3 * var(--sk-px)); height: calc(3 * var(--sk-px)); background: var(--sk-curtain-word); box-shadow: 0 0 0 var(--sk-px) var(--sk-curtain-night); }
.hubB__pin::after { content: ""; position: absolute; left: 0; width: var(--sk-px); background: var(--sk-curtain-word); }
.hubB__pin--up::after { bottom: calc(1 * var(--sk-px)); height: calc(10 * var(--sk-px)); }
.hubB__pin--down::after { top: calc(1 * var(--sk-px)); height: calc(10 * var(--sk-px)); }
.hubB__tag { position: absolute; left: 0; transform: translateX(-30%); display: flex; align-items: center; gap: calc(2 * var(--sk-px)); padding: var(--sk-px) calc(3 * var(--sk-px)); white-space: nowrap; font-size: 13px; }
.hubB__pin--up .hubB__tag { bottom: calc(11 * var(--sk-px)); }
.hubB__pin--down .hubB__tag { top: calc(11 * var(--sk-px)); }
.hubB__tag small { font-size: 11px; color: var(--sk-curtain-status); }
.hubB__tag small.hand { color: var(--sk-curtain-accent); }
.hubB__pin--end .hubB__tag { transform: translateX(-88%); }
.hubB__pin--on .hubB__tag { background: var(--sk-curtain-word); color: var(--sk-curtain-night); }
.hubB__pin--on .hubB__tag small { color: var(--sk-curtain-night); }
.hubB__legend { position: fixed; left: 0; right: 0; bottom: max(4vh, calc(6 * var(--sk-px))); margin: auto; width: max-content; display: flex; gap: calc(6 * var(--sk-px)); align-items: center; padding: calc(2 * var(--sk-px)) calc(5 * var(--sk-px)); font-size: 12px; }
.hubB__legend .curtain__word { margin: 0; height: calc(8 * var(--sk-px)); }
`, script: `document.querySelector('.curtain__world').append(...document.querySelectorAll('.hubB__pin'))`, body: `<div class="hub">
${pin(212, 286, "up", `${icon("home")}<b>Accueil</b><small class="hand">3 à votre main</small>`, true)}
${pin(250, 178, "up", `${icon("plan")}Planification<small>2 à trier</small>`)}
${pin(144, 322, "down", `${icon("watch")}Observabilité<small>4 sessions</small>`)}
${pin(98, 352, "down", `${icon("agent")}Agents<small>7</small>`)}
${pin(330, 262, "up", `${icon("library")}Bibliothèque`)}
${pin(360, 272, "down", `${icon("board")}Refonte du paiement<small>2 attendent</small>`)}
${pin(452, 300, "down", `${icon("board")}Requêtes<small>3 à trier</small>`, false, true)}
${pin(456, 268, "up", `${icon("board")}Site public<small>en pause</small>`, false, true)}
<div class="hubB__legend hub__box">${nameHtml(DATA.name)}<span>${icon("back")} Reprendre <kbd>Échap</kbd></span><span>← → parcourir · ↵ aller</span><span>v${DATA.version}</span></div>
</div>` };

// C · the shore: a column at the sidebar's place, the scene to its right, the instance's state as cartouches across the sky.
const C_ = { css: `
.hubC { position: absolute; left: 0; top: 0; bottom: 0; width: min(100vw, calc(17rem + 30 * var(--sk-px))); padding: calc(6 * var(--sk-px)) calc(4 * var(--sk-px)); overflow: auto; border-width: 0 var(--sk-px) 0 0; box-shadow: var(--sk-px) 0 0 var(--sk-curtain-night), calc(2 * var(--sk-px)) 0 0 var(--sk-curtain-haze); display: flex; flex-direction: column; gap: var(--sk-px); }
.hubC .curtain__word { margin: 0 0 calc(1 * var(--sk-px)); }
.hubC__pipeRow { display: grid; grid-template-columns: auto 1fr auto; align-items: center; column-gap: calc(3 * var(--sk-px)); row-gap: var(--sk-px); }
.hubC__pipeRow .hub__pipe { grid-column: 2 / 4; width: 100%; }
.hubC__sky { position: absolute; top: calc(5 * var(--sk-px)); right: calc(5 * var(--sk-px)); display: flex; gap: calc(5 * var(--sk-px)); }
.hubC__chip { display: flex; align-items: center; gap: calc(2 * var(--sk-px)); padding: var(--sk-px) calc(3 * var(--sk-px)); font-size: 12px; color: var(--sk-curtain-word); }
.hubC__chip small { color: var(--sk-curtain-status); font-size: 11px; }
.hubC__resume { position: absolute; left: calc(17rem + 30 * var(--sk-px)); right: 0; bottom: max(7vh, calc(10 * var(--sk-px))); margin: auto; width: max-content; padding: calc(3 * var(--sk-px)) calc(6 * var(--sk-px)); display: grid; justify-items: center; gap: var(--sk-px); }
.hubC__resume p { margin: 0; font-size: 12px; }
`, body: `<div class="hub">
<nav class="hubC hub__box" aria-label="Le lac">
${nameHtml(DATA.name)}
<p class="hub__meta" style="text-align:left;margin:0 0 calc(2 * var(--sk-px))">propulsé par Debussy v${DATA.version}</p>
<a class="hub__row" href="#">${icon("home")}Accueil<span class="hub__note hub__note--hand">3</span>${kbd("g h")}</a>
<a class="hub__row" href="#">${icon("plan")}Planification<span class="hub__note">2</span>${kbd("g p")}</a>
<p class="hub__head">Boards</p>
${DATA.boards.map((b, i) => `<a class="hub__row hubC__pipeRow${b.paused ? " hub__row--paused" : ""}${i === 0 ? " hub__row--on" : ""}" href="#">${icon("board")}<span>${b.name}</span><span class="hub__note">${b.note}</span>${pipe(b.segs)}</a>`).join("")}
<p class="hub__head">Opération</p>
<a class="hub__row" href="#">${icon("agent")}Agents${kbd("g a")}</a>
<a class="hub__row" href="#">${icon("library")}Bibliothèque${kbd("g l")}</a>
<a class="hub__row" href="#">${icon("watch")}Observabilité<span class="hub__note">4</span>${kbd("g o")}</a>
<a class="hub__row" href="#">${icon("instance")}Instance${kbd("g i")}</a>
</nav>
<div class="hubC__sky"><span class="hubC__chip hub__box">${icon("watch")}4 / 6 <small>sessions</small></span><span class="hubC__chip hub__box">${icon("instance")}au calme <small>machine</small></span><span class="hubC__chip hub__box">${icon("account")}62 % <small>quota</small></span></div>
<a class="hubC__resume hub__box hub__row" href="#" style="display:grid">${icon("back")}<b>Reprendre</b><p>${DATA.here}</p>${kbd("Échap")}</a>
</div>` };

const out = arg("out", "out/hub"), scene = readFileSync(arg("scene"), "utf8");
mkdirSync(out, { recursive: true });
const browser = await chromium.launch();
const shots = [["A", A, [[1440, 900, "dark"], [1440, 900, "light"], [390, 844, "dark"]]], ["B", B, [[1440, 900, "dark"], [1440, 900, "light"]]], ["C", C_, [[1440, 900, "dark"], [1440, 900, "light"]]]];
for (const [k, v, sizes] of shots) for (const [w, h, mode] of sizes) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  const move = `<script>document.querySelector('.curtain').append(...document.querySelectorAll('body > .hub'));${v.script ?? ""}</script>`;
  await page.setContent(pageHtml(scene, { mode, motion: "still", ui: "none", css: BASE + v.css, body: v.body + move }));
  const f = `${out}/${k}-${w}x${h}-${mode}.png`;
  await page.screenshot({ path: f }); console.log(f); await page.close();
}
await browser.close();
