import fs from 'node:fs'
import { createRequire } from 'node:module'
const require = createRequire('/media/jcbianic/FastData/jcbianic/Projets/inklyne/frontend/package.json')
const { chromium } = require('playwright')
const m = JSON.parse(fs.readFileSync('metrics.json'))
const img = n => 'data:image/png;base64,' + fs.readFileSync(`frames/${n}.png`).toString('base64')
const fr = (k, i, t, cap, cls = '') => `<figure class="${cls}"><img src="${img(k + '-' + i)}"><figcaption><b>${t} ms</b> ${cap}</figcaption></figure>`
const row = (title, sub, bFrames, bVerdict, bCls, aFrames, aVerdict, aCls) => `
<section><div class="lab"><b>${title}</b><small>${sub}</small></div>
<div class="opt"><h3>B · tout différé</h3><div class="strip">${bFrames}</div><p class="v ${bCls}">${bVerdict}</p></div>
<div class="opt"><h3>A / C · petit script bloquant</h3><div class="strip">${aFrames}</div><p class="v ${aCls}">${aVerdict}</p></div></section>`
const html = `<!doctype html><meta charset="utf-8"><style>
@font-face{font-family:Inter;src:url(../fonts/inter-latin.woff2) format("woff2");font-weight:100 900}
body{margin:0;padding:22px 24px;background:#ddd8cf;font-family:Inter,system-ui,sans-serif;color:#23211e;width:1180px}
h1{font-size:18px;margin:0 0 4px}.lead{font-size:13px;line-height:1.45;color:#5b564e;margin:0 0 16px}.tag{font-size:10.5px;font-weight:700;letter-spacing:.05em;text-transform:uppercase;color:#7a4b2a}
section{display:grid;grid-template-columns:130px 1fr 1fr;gap:14px;margin-top:16px;padding-top:14px;border-top:1px solid #c4bdb0}
.lab{font-size:15px}.lab small{display:block;font-size:12px;color:#6b665e;margin-top:4px;line-height:1.35}
h3{font-size:12.5px;margin:0 0 8px}.strip{display:flex;gap:8px}
figure{margin:0}figure img{width:195px;height:260px;object-fit:cover;object-position:top;display:block;border:1px solid #b9b2a5;border-radius:8px}
figure.bad img{border:2px solid #c2552f}figcaption{font-size:11.5px;margin-top:4px;line-height:1.3;width:195px}
.v{margin:8px 0 0;font-size:12px;line-height:1.4;padding:5px 7px;border-radius:6px;max-width:400px}.ok{background:#dcebd9}.ko{background:#f4d9cf}.eq{background:#ece7de}
.foot p{font-size:12.5px;line-height:1.5;margin:8px 0 0;color:#3c3933}</style>
<h1>Grill 1.4.5 · q7 — script bloquant en tête de page : A / C contre tout différé (B)</h1>
<p class="lead"><span class="tag">Maquette de Design, pas une capture de l'app.</span> Page d'accueil factice à 390 px servie en local, réseau « 4G lente » de Lighthouse (RTT 150 ms, 1,6 Mb/s) et processeur ×4 ; médiane de 5 passes, les images sont celles d'une passe. B : script de 0,3 Ko en <i>defer</i> dans l'en-tête. A : même script, synchrone et préchargé. Le temps affiché est celui de l'image à l'écran depuis le début de la navigation. Le coût réel se mesure en Lighthouse sur le build de #2668.</p>
${row('Mode sombre', 'navigateur réglé sombre, page arrivée sur /',
  fr('b-dark', 1, m['b-dark'].first, 'page sombre dès la 1ʳᵉ image'), 'Aucun éclair clair dans la maquette : le script différé arrive avec la feuille de style et s\'exécute avant la 1ʳᵉ peinture.', 'eq',
  fr('a-dark', 1, m['a-dark'].first, 'page sombre dès la 1ʳᵉ image'), `Même résultat, +${m['a-dark'].first - m['b-dark'].first} ms : le bloquant garantit l'ordre au lieu de le parier.`, 'eq')}
${row('Connecté', 'cookie de session présent',
  fr('b-in', 1, m['b-in'].first, '« Mes projets » dès la 1ʳᵉ image'), 'Pas d\'éclair « Créer un compte » dans la maquette, pour la même raison.', 'eq',
  fr('a-in', 1, m['a-in'].first, '« Mes projets » dès la 1ʳᵉ image'), `+${m['a-in'].first - m['b-in'].first} ms, dans le bruit des mesures (±30 ms).`, 'eq')}
${row('Navigateur anglais', 'arrive sur /, la page est en français',
  fr('b-en', 1, m['b-en'].first, 'page FRANÇAISE d\'abord', 'bad') + fr('b-en', 2, m['b-en'].last, 'puis page anglaise'), `Éclair de langue : le français reste ${m['b-en'].last - m['b-en'].first} ms, puis la page se recharge. Le seul des trois qui apparaît.`, 'ko',
  fr('a-en', 1, m['a-en'].first, 'page anglaise, rien avant (blanc)'), `Plus d'éclair, mais l'anglais n'arrive pas plus tôt (${m['a-en'].last} contre ${m['b-en'].last} ms) : la redirection coûte un aller-retour. C (annonces directement sur /en) l'évite et n'affiche que la page anglaise (non mesuré, à ~0,5 s comme les autres lignes si on en juge par elles).`, 'ok')}
<div class="foot"><p><b>Ce que la maquette dit.</b> Le bloquant achète d'abord la langue ; pour le thème et le connecté il achète surtout de ne pas dépendre de l'ordre d'arrivée des fichiers (un script différé plus gros ou chargé après la feuille de style ferait l'éclair). Son coût ici : de 10 à 30 ms, à confirmer sur la vraie page.</p>
<p><b>Dans #2668 (branche perf/landing-weight).</b> Le script d'amorçage bloquant existe déjà : <code>landing-runtime/boot.ts</code>, « synchronous in &lt;head&gt;, before first paint », posé par <code>useLandingStatic.ts:37</code> (<code>{ src: boot }</code>, le runtime en <code>defer</code>). Il pose le drapeau de session et décide la redirection de langue. Le thème n'y est pas posé : <code>theme.ts:2</code> dit que le script en ligne de @nuxtjs/color-mode « already ran before paint » et <code>widgets.ts:238</code> s'appuie sur son assistant ; reste à vérifier sur le vrai build que ce script en ligne est encore émis sous la règle <code>noScripts</code> (sinon le sombre éclaire).</p></div>`
fs.writeFileSync('board.html', html)
const b = await chromium.launch(); const p = await b.newPage({ viewport: { width: 1228, height: 800 }, deviceScaleFactor: 1 })
await p.goto('file://' + process.cwd() + '/board.html'); await p.waitForTimeout(400)
await p.screenshot({ path: '../../../../bridge/review/grill-1.4.5-q7-script-bloquant.png', fullPage: true }); await b.close()
