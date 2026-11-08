// Capture des planches q11 et q13 de la grill 1.4.4.
// Usage : node capture.mjs   (playwright vient du frontend d'inklyne)
import { createRequire } from 'node:module'
import path from 'node:path'
import fs from 'node:fs'
import { fileURLToPath } from 'node:url'
const require = createRequire('/media/jcbianic/FastData/jcbianic/Projets/inklyne/frontend/package.json')
const { chromium } = require('playwright')
const here = path.dirname(fileURLToPath(import.meta.url))
const out = path.resolve(here, '../../../../bridge/review')
const jobs = [
  ['q13.html', [['board-annonce', 'grill-1.4.4-q13-annonce-avant-blocage.png'], ['board-blocage', 'grill-1.4.4-q13-blocage-compte-a-rebours.png']]],
  ['q11.html', [['board-q11', 'grill-1.4.4-q11-tiroir-sans-compte.png']]],
]
const browser = await chromium.launch()
const metrics = {}
for (const [file, shots] of jobs) {
  const page = await browser.newPage({ viewport: { width: 1340, height: 900 }, deviceScaleFactor: 1 })
  await page.goto('file://' + path.join(here, file))
  await page.waitForSelector('body[data-ready="1"]')
  await page.waitForTimeout(300)
  for (const [id, name] of shots) {
    await page.locator('#' + id).screenshot({ path: path.join(out, name) })
    console.log(name)
  }
  metrics[file] = await page.evaluate(() => window.__metrics || null)
  await page.close()
}
fs.writeFileSync(path.join(here, 'metrics.json'), JSON.stringify(metrics, null, 1))
await browser.close()
