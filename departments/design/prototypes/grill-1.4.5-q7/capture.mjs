import { createRequire } from 'node:module'
import fs from 'node:fs'
const require = createRequire('/media/jcbianic/FastData/jcbianic/Projets/inklyne/frontend/package.json')
const { chromium } = require('playwright')
import { serve } from './site.mjs'
import crypto from 'node:crypto'

const PORT = 4777
const srv = await serve(PORT)
const browser = await chromium.launch()
// Lighthouse « slow 4G » simulé : RTT 150 ms, 1,6 Mb/s descendant, 750 kb/s montant, CPU x4
const NET = { offline: false, latency: 150, downloadThroughput: 1.6e6 / 8, uploadThroughput: 750e3 / 8 }
const visitors = {
  dark: { colorScheme: 'dark', locale: 'fr-FR', cookies: [] },
  in: { colorScheme: 'light', locale: 'fr-FR', cookies: [{ name: 'ink_session', value: '1', url: `http://localhost:${PORT}` }] },
  en: { colorScheme: 'light', locale: 'en-US', cookies: [] },
}
async function run(v, who) {
  const ctx = await browser.newContext({ viewport: { width: 390, height: 520 }, deviceScaleFactor: 1, isMobile: true, hasTouch: true, ...visitors[who], cookies: undefined })
  if (visitors[who].cookies.length) await ctx.addCookies(visitors[who].cookies)
  const page = await ctx.newPage()
  const cdp = await ctx.newCDPSession(page)
  await cdp.send('Network.enable'); await cdp.send('Network.emulateNetworkConditions', NET)
  await cdp.send('Emulation.setCPUThrottlingRate', { rate: 4 })
  const frames = []; let t0 = null
  cdp.on('Page.screencastFrame', async f => {
    frames.push({ t: f.metadata.timestamp * 1000, data: f.data }); cdp.send('Page.screencastFrameAck', { sessionId: f.sessionId }).catch(() => {})
  })
  await cdp.send('Page.startScreencast', { format: 'png', everyNthFrame: 1, maxWidth: 390, maxHeight: 520 })
  t0 = Date.now()
  const tNav = performance.timeOrigin + performance.now()
  await page.goto(`http://localhost:${PORT}/${v}/`, { waitUntil: 'load' })
  await page.waitForTimeout(1200)
  await cdp.send('Page.stopScreencast')
  await ctx.close()
  if (!frames.length) return []
  const start = Math.min(frames[0].t, t0) // t0 en ms epoch ; frames[0].t est un timestamp CDP (s) en ms
  return frames.map(f => ({ ...f, rel: f.t - t0 }))
}
const out = {}
for (const who of Object.keys(visitors)) for (const v of ['b', 'a']) {
  // 5 passes pour les temps, la dernière garde les images
  const runs = []
  for (let i = 0; i < 5; i++) runs.push(await run(v, who))
  out[`${v}-${who}`] = runs
}
await browser.close(); srv.close()
fs.writeFileSync('runs.json', JSON.stringify(out))
console.log(Object.fromEntries(Object.entries(out).map(([k, r]) => [k, r.map(x => x.length)])))
