const { chromium } = require("/media/jcbianic/FastData/jcbianic/Projets/inklyne/frontend/node_modules/playwright");
const fs = require("fs");
(async () => {
  const b = await chromium.launch({ executablePath: "/usr/bin/google-chrome" });
  const ctx = await b.newContext({ viewport: { width: 375, height: 560 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true,
    recordVideo: { dir: "/tmp/q10/vid", size: { width: 375, height: 560 } } });
  const p = await ctx.newPage();
  const cap = async (html, ms = 3800) => { await p.evaluate(h => window.setCaption(h), html); await p.waitForTimeout(ms); };
  const tapAt = async (x, y) => {
    await p.evaluate(([x, y]) => { const d = document.createElement("div"); d.className = "tapdot"; d.style.left = x + "px"; d.style.top = y + "px"; document.body.appendChild(d); setTimeout(() => d.style.opacity = 0, 700); setTimeout(() => d.remove(), 1400); }, [x, y]);
    await p.waitForTimeout(250); await p.touchscreen.tap(x, y);
  };
  const center = async sel => { const r = await p.locator(sel).first().boundingBox(); return [r.x + r.width / 2, r.y + r.height / 2]; };
  const go = async q => { await p.goto("http://localhost:5199/?" + q, { waitUntil: "networkidle" }); await p.waitForTimeout(600); };
  const LOCK_TODAY = '[data-testid="coach-reading-stance-option-scenes"] [role="button"]';
  const LOCK_PLAN = 'button[aria-label^="Se déverrouille"]';

  // 1. Today
  await go("v=today");
  await cap("<b>1/3 · Aujourd'hui</b>, téléphone 375 px. Un écrivain sans lecture solide : 3 postures sur 5 sont verrouillées, chacune avec un petit cadenas.", 4500);
  await cap("Je touche le cadenas de « Focale : scènes »…", 1500);
  await tapAt(...await center(LOCK_TODAY));
  await cap("…rien ne s'ouvre. L'explication est une infobulle : elle ne répond qu'à la souris et au clavier, jamais au doigt.", 4500);
  await tapAt(...await center('[data-testid="coach-reading-stance-option-characters"]'));
  await cap("Toucher la pastille ne dit rien non plus : elle est grisée, sans un mot. <b>Sur téléphone, on ne peut pas savoir pourquoi.</b>", 4500);

  // 2. Plan #2226
  await go("v=plan");
  await cap("<b>2/3 · Ce que #2226 prévoit</b> : le cadenas devient un bouton qui ouvre une bulle au toucher, comme dans l'en-tête de la lecture.", 4500);
  await tapAt(...await center(LOCK_PLAN));
  await cap("La bulle s'ouvre : « Se déverrouille quand les fondations sont solides. » La posture reste non choisie. Ça marche.", 4500);
  await tapAt(30, 40);
  await p.waitForTimeout(500);
  await go("v=plan&hit=1");
  await cap("En rouge, la zone de toucher de chaque cadenas : 44 px, la taille minimale pour un doigt. Elle élargit chaque pastille : <b>4 rangées au lieu de 3</b>.", 5000);
  await cap("La crainte de q10 : que cette zone déborde sur la pastille voisine. Mesuré ici, non : elle dépasse de 5,5 px, et l'espace entre deux rangées fait 6 px.", 5500);
  await go("v=plan&hit=1&avail=incomplete,complete,scenes,characters");
  await cap("Cas où une seule posture est verrouillée : je touche le bas de la pastille active juste au-dessus du cadenas…", 2500);
  const above = await p.evaluate(() => {
    const lock = document.querySelector('button[aria-label^="Se déverrouille"]').getBoundingClientRect();
    const it = [...document.querySelectorAll('[data-slot="item"]')].map(e => e.getBoundingClientRect())
      .filter(r => r.bottom <= lock.top + 8 && r.left < lock.right && r.right > lock.left).sort((a, b) => b.bottom - a.bottom)[0];
    return [Math.min(Math.max(lock.left + lock.width / 2, it.left + 4), it.right - 4), it.bottom - 3];
  });
  await tapAt(...above);
  await cap("…c'est bien la pastille qui est choisie (voir « Posture choisie »), pas le cadenas. Dans ce navigateur, pas de vol de toucher.", 5000);

  // 3. Fallback B
  await go("v=fallback");
  await cap("<b>3/3 · Repli B</b> : plus de cadenas dans les pastilles. Une ligne sous le groupe dit pourquoi elles sont grisées, dès qu'une l'est.", 5000);
  await tapAt(...await center('[data-testid="coach-reading-stance-option-scenes"]'));
  await cap("Rien à toucher : c'est lisible tout de suite. 3 rangées, comme aujourd'hui. Le texte de cette ligne est nouveau (FR/EN à écrire).", 5000);
  const v = p.video(); await ctx.close(); const vp = await v.path(); await b.close();
  fs.copyFileSync(vp, "/media/jcbianic/FastData/jcbianic/Projets/guildery/bridge/review/design-1.3.14-q10-cadenas-375-fr.webm");
  console.log("ok");
})();
