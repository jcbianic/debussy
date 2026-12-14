# site/

The public page of Debussy, served by GitHub Pages at <https://debussy.sh/> (workflow `.github/workflows/pages.yml`, on a
push to `main` or by hand). English and French on one page.

- **Build**: `python3 -I site/src/build.py` from the repository root (Python 3 alone, no dependency) writes `site/_site/`:
  `index.html`, `404.html`, one `docs/<slug>/index.html` per line of `DOCS`, `blog/index.html` and one `blog/<slug>/index.html` per line of
  `POSTS`, `og.png`, and the film's six files in `media/`. Each page is one self-contained file: open `site/_site/index.html` from disk to preview it
  (`?lang=fr` or `#fr` forces French, `?shot=3` freezes the film in the middle of its third shot).
- **Pages and policy**: the build reasons in pages (`Page`: output path, html, policy). `POLICY` in `build.py` says once what each
  page may and must contain (install command, share tags, agent's name, absolute-path links); the guards read it. A new page is a
  new line of `POLICY`.
- **Doc pages**: `DOCS` in `build.py` lists them in reading order (slug, English title and description); the doc bar, the pager and the
  footer's list follow it. Each page is a fragment `src/docs/<slug>.html` (the content of `<main>`, ending with `{{PAGER}}`) inside
  `src/docs/frame.html` (header, doc bar, footer), with `docs/docs.css`. To add one: a line of `DOCS`, the fragment, its French keys in
  `fr.json` (`doc_<slug>`, `doc_<slug>_tab`, `doc_<slug>_meta`, plus its own), a line of `POLICY`, and a section of `traceabilite.md`
  that cites each key. Links between pages are relative and name `index.html` (from disk, a folder opens its listing). A doc page's
  policy (`translated`, `max_words`) makes the build refuse a text with no `data-t` or `translate="no"` ancestor, a label with no
  `data-ta`, a word the glossary retires (ticket, task, workflow, pipeline, kanban, role, orchestrator, worker, in both languages,
  on the text and the French values, not on attributes) and more than 1 000 English words in `<main>`.
- **Blog**: `POSTS` in `build.py` lists the posts, newest first (slug, date, English title and description); `blog/index.html` lists
  them. Each post is a fragment `src/blog/<slug>.html` (its `<main>`, with `{{DATE}}` and `{{PAGER}}`, the way back to the list) in the
  same `frame.html` as the doc pages, whose links start from `{{ROOT}}`, the way back to the site's root. A post's French keys are
  `blog_<slug>`, `blog_<slug>_tab`, `blog_<slug>_meta` and its own; its policy is `POST_POLICY` (1 200 words); it has its section of
  `traceabilite.md`, « Blog · <slug> ».
- **One language for the whole site**: the French of the pages is in `src/fr.json` (`~` is the narrow no-break space), except the few passing strings the scripts say through `Lang.say({en, fr})`
  (the copy labels of `copy.js`, play and pause in `script.js`): the build does not check those, nor the retired words in them. The build injects into
  each page only the keys it uses, and fails on a key with no French text or a French text no page uses. `src/lang.js` is the one
  place of the language rule (`?lang=`, then `#fr`/`#en`, then the saved `debussy-lang`, then the browser) and gives
  `Lang.now()`, `Lang.t(key)`, `Lang.say({en, fr})`, `Lang.on(fn)`. After each change it adds `?lang=` to every relative link to
  another page: from disk, `localStorage` is not shared between pages in every browser, the address is.
- **Sources**: `src/` (head, bodies, CSS, script, `lang.js`, `copy.js`, `fr.json`, icons, the embedded font JetBrains Mono, OFL, the 404, the share image and its
  drawing `og.html`). The scene is the console's curtain (ADR 0114): the build reads its drawing, its palette, its pixel letters and
  what moves it from their only copy under `core/console/app/`, and redraws none of it. The logo is `brand/logo/` (v6a, *Le Fuseau*),
  its only copy: the build turns its marks into the page's symbols and favicon, and the product's README shows its lockups.
- **One address**: `BASE_URL` in `build.py`. The share tags (canonical, `og:*`, `twitter:*`) are absolute on it; the 404's way back is
  its path (`/`); everything else is a fragment or inlined, so the page holds under a sub-path.
- **Guards**: the build refuses any request the page would make (script, style sheet, font, image, frame, `fetch`, import), any URL
  outside its list (links to `github.com/jcbianic/debussy`, the install command in its two places, the share tags on `BASE_URL`), the agent's name
  outside the requirements, the retired words, and a page over 350 KB (the scene alone weighs 98 KB). The film is the one exception to "no request": on the home page only
  (`Policy.media`), the closed list `MEDIA` of its files beside the page, and the one line that swaps their language (`SWAP`); each file
  at most 10 MB, and its captions checked against the page's (`check_film`). `build.check_site` reads the pages together: each relative link leads to a built page and to an id of it, no
  `href="/…"` outside the 404, every `data-t`/`data-ta` key translated, no orphan translation. `core/tests/test_site.py` runs the
  build and makes each guard bite on a seeded page, so the fast track (`debussy test --fast`) checks the site on every pull request.
- **The install command** is the README's, written once in `build.py` (`INSTALL`): change both together. The page shows it in two
  places only: its own block (`#cmd-install`) and the agent prompt (`#cmd-prompt`), which `build.py` builds from it (`PROMPT`).
- **The agent prompt** is `PROMPT` in `build.py`, English only on both languages, shown in full above "Or by hand", drawn line by line (a numbered line wraps under its text; `--language`, the other flags and `| sh` are never cut) and copied as
  shown: the build checks that the `<code>` of `#cmd-prompt` holds only the `<span>`s of those lines and that its text is `PROMPT`. Any change to it goes through the guards
  (no agent name, no retired word, no URL outside the list) and updates its lines in `traceabilite.md`.
- **og.png** (1200 × 630) is committed, not built: after a change to `src/og.html`, fill it as the build does (`build.fill`, its
  `{{CSS}}` being `base.css` and `hero.css`, with `data-curtain="still"` on `<html>`) and render it in a browser at 1200 × 630, then
  replace `src/og.png`. The build checks its size.
- **The video** of the hero (`site/media/console-{en,fr}.{mp4,jpg,vtt}`) is filmed on the console of a nightly by `site/tools/video/`
  (Playwright capture on a throwaway demo instance, Remotion edit): a tool of the site alone, with its own `package.json`, that neither the
  build, nor the product's install, nor its tests touch. See the head of `site/tools/video/tourner.mjs`.
- **Traceability**: `traceabilite.md` ties each sentence of the page to its source in the product. A pull request that changes a
  sentence of the page, or a label of the console the preview shows, updates it in both languages.
