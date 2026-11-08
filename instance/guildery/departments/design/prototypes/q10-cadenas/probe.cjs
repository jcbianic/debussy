const { chromium } = require("/media/jcbianic/FastData/jcbianic/Projets/inklyne/frontend/node_modules/playwright");
(async () => {
  const b = await chromium.launch({ executablePath: "/usr/bin/google-chrome" });
  const open = async (v, w, avail) => {
    const ctx = await b.newContext({ viewport: { width: w, height: 640 }, deviceScaleFactor: 2, isMobile: true, hasTouch: true });
    const p = await ctx.newPage();
    await p.goto(`http://localhost:5199/?v=${v}&avail=${avail}`, { waitUntil: "networkidle" }); await p.waitForTimeout(500);
    return [ctx, p];
  };
  // 1. today: tap the lock
  { const [ctx, p] = await open("today", 375, "incomplete,complete");
    const lock = p.locator('[data-testid="coach-reading-stance-option-scenes"] [role="button"]');
    await lock.tap(); await p.waitForTimeout(800);
    const ctx2 = await b.newContext({ viewport: { width: 1280, height: 600 } }); const d = await ctx2.newPage();
    await d.goto("http://localhost:5199/?v=today", { waitUntil: "networkidle" }); await d.locator('[data-testid="coach-reading-stance-option-scenes"] [role="button"]').hover(); await d.waitForTimeout(1200);
    console.log("today desktop hover -> tooltip:", await d.getByText("Se déverrouille quand").count()); await ctx2.close();
    console.log("today tap lock -> tooltip visible:", await p.getByText("Se déverrouille quand").count(), "chosen:", await p.textContent("[data-chosen]"));
    await ctx.close(); }
  // 2. plan: tap lock, geometry
  for (const w of [375, 320]) for (const avail of ["incomplete,complete", "incomplete,complete,scenes,characters"]) {
    const [ctx, p] = await open("plan", w, avail);
    const geo = await p.evaluate(() => {
      const items = [...document.querySelectorAll('[data-slot="item"]')].map(e => ({ v: e.querySelector('[data-testid^="coach-reading-stance-option-"]').dataset.testid.split("-").pop(), r: e.getBoundingClientRect(), dis: !!e.querySelector('[data-disabled]') }));
      const locks = [...document.querySelectorAll('[data-slot="item"] button[aria-label^="Se déverrouille"]')].map(bt => ({ own: bt.closest('[data-slot="item"]').querySelector('[data-testid^="coach-reading-stance-option-"]').dataset.testid.split("-").pop(), r: bt.getBoundingClientRect() }));
      const ov = [];
      for (const l of locks) for (const it of items) if (it.v !== l.own) {
        const x = Math.max(0, Math.min(l.r.right, it.r.right) - Math.max(l.r.left, it.r.left)), y = Math.max(0, Math.min(l.r.bottom, it.r.bottom) - Math.max(l.r.top, it.r.top));
        if (x * y > 0) ov.push(`${l.own}-lock over ${it.v}${it.dis ? "(locked)" : "(ACTIVE)"} ${Math.round(x)}x${Math.round(y)}px`);
      }
      const rows = new Set(items.map(i => Math.round(i.r.top))).size;
      return { rows, lockSize: locks.map(l => `${Math.round(l.r.width)}x${Math.round(l.r.height)}`), pillH: Math.round(items[0].r.height), ov };
    });
    let opened = null;
    if (w === 320) { await p.locator('[data-slot="item"] button[aria-label^="Se déverrouille"]').first().tap(); await p.waitForTimeout(600);
      opened = await p.getByText("Se déverrouille quand").count(); }
    console.log("plan", w, avail, JSON.stringify(geo), "popover after tap:", opened);
    await ctx.close(); }
  // 3. today rows
  for (const w of [375, 320]) { const [ctx, p] = await open("today", w, "incomplete,complete");
    console.log("today rows", w, await p.evaluate(() => new Set([...document.querySelectorAll('[data-slot="item"]')].map(e => Math.round(e.getBoundingClientRect().top))).size)); await ctx.close(); }
  await b.close();
})();
