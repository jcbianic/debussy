// Maquette Design q7 : mini-serveur de la page d'accueil, deux variantes.
//  /b/  = tout différé (script en fin d'en-tête, defer)    /a/ = petit script bloquant préchargé
import http from 'node:http'
import fs from 'node:fs'
import path from 'node:path'
const root = path.dirname(new URL(import.meta.url).pathname)
const fonts = path.join(root, '..', 'fonts')

const css = `
@font-face{font-family:Gloock;src:url(/gloock.woff2) format("woff2");font-display:swap}
:root{--bg:#e9edf0;--fg:#16181d;--muted:#4c525c;--line:#c9cfd6;--mark:#f3c623}
html.dark{--bg:#14171c;--fg:#eceef1;--muted:#a3a9b3;--line:#2c323b}
*{box-sizing:border-box}body{margin:0;background:var(--bg);color:var(--fg);font:17px/1.5 Georgia,serif}
header{display:flex;align-items:center;gap:8px;height:64px;padding:0 12px 0 16px;border-bottom:1px solid var(--line)}
.logo{font:26px Gloock,Georgia,serif;margin-right:auto}.logo b{color:#d9a400;font-weight:inherit}
.cta{display:inline-flex;align-items:center;min-height:44px;padding:0 14px;border:1px solid var(--fg);font:11px/1 ui-monospace,monospace;letter-spacing:.08em;text-transform:uppercase;color:var(--fg);text-decoration:none}
main{padding:28px 20px}h1{font:40px/1.08 Gloock,Georgia,serif;margin:0 0 16px}
p{color:var(--muted);margin:0 0 14px}.mark{background:var(--mark);color:#16181d;padding:0 2px}
html.in .out-only{display:none}html:not(.in) .in-only{display:none}`

const boot = `(function(){var d=document.documentElement,s=null,t=null
try{t=localStorage.getItem('theme')}catch(e){}
if(t==='dark'||((!t||t==='system')&&matchMedia('(prefers-color-scheme: dark)').matches))d.classList.add('dark')
if(/(^|; )ink_session=1/.test(document.cookie))d.classList.add('in')
if(!/\\/en\\//.test(location.pathname)&&/^en/i.test(navigator.language)){location.replace(location.pathname+'en/')}})()`

const page = (v, lang) => {
  const fr = lang === 'fr'
  const base = '/' + v + '/'
  const head = v === 'a'
    ? `<link rel="preload" href="/boot.js" as="script"><script src="/boot.js"></script>`
    : `<script src="/boot.js" defer></script>`
  return `<!doctype html><html lang="${lang}"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>inklyne</title><link rel="preload" href="/gloock.woff2" as="font" type="font/woff2" crossorigin>${head}<link rel="stylesheet" href="/s.css"></head>
<body><header><span class="logo">ink<b>l</b>yne</span>
<a class="cta out-only" href="#">${fr ? 'Créer un compte' : 'Create account'}</a>
<a class="cta in-only" href="#">${fr ? 'Mes projets' : 'My projects'}</a></header>
<main><h1>${fr ? 'Vous écrivez pendant que votre IA reste dans la marge.' : 'You write while your AI stays in the margin.'}</h1>
<p>${fr ? 'Taper une note de lecture surligne <span class="mark">son passage</span>.' : 'Tap a reading note and it highlights <span class="mark">its passage</span>.'}</p></main></body></html>`
}

export function serve(port) {
  const srv = http.createServer((req, res) => {
    const u = req.url.split('?')[0]
    const send = (type, body) => { res.writeHead(200, { 'content-type': type, 'cache-control': 'no-store' }); res.end(body) }
    if (u === '/s.css') return send('text/css', css)
    if (u === '/boot.js') return send('text/javascript', boot)
    if (u === '/gloock.woff2') return send('font/woff2', fs.readFileSync(path.join(fonts, 'gloock-latin.woff2')))
    const m = u.match(/^\/([ab])\/(en\/)?$/)
    if (m) return send('text/html; charset=utf-8', page(m[1], m[2] ? 'en' : 'fr'))
    res.writeHead(404); res.end()
  })
  return new Promise(r => srv.listen(port, () => r(srv)))
}
