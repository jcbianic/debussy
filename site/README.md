# site/

The public page of Debussy, served by GitHub Pages at <https://debussy.sh/> (workflow `.github/workflows/pages.yml`, on a
push to `main` or by hand). English and French on one page.

- **Build**: `python3 -I site/src/build.py` from the repository root (Python 3 alone, no dependency) writes `site/_site/`:
  `index.html`, `404.html`, `og.png`. Each page is one self-contained file: open `site/_site/index.html` from disk to preview it
  (`?lang=fr` or `#fr` forces French, `?shot=3` freezes the third shot of the preview).
- **Sources**: `src/` (head, bodies, CSS, script, icons, the embedded font JetBrains Mono, OFL, the 404, the share image and its
  drawing `og.html`). The scene is the console's curtain (ADR 0114): the build reads its drawing, its palette, its pixel letters and
  what moves it from their only copy under `core/console/app/`, and redraws none of it. The logo is `brand/logo/` (v6a, *Le Fuseau*),
  its only copy: the build turns its marks into the page's symbols and favicon, and the product's README shows its lockups.
- **One address**: `BASE_URL` in `build.py`. The share tags (canonical, `og:*`, `twitter:*`) are absolute on it; the 404's way back is
  its path (`/`); everything else is a fragment or inlined, so the page holds under a sub-path.
- **Guards**: the build refuses any request the page would make (script, style sheet, font, image, frame, `fetch`, import), any URL
  outside its list (links to `github.com/jcbianic/debussy`, the install command in its two places, the share tags on `BASE_URL`), the agent's name
  outside the requirements, the retired words, and a page over 350 KB (the scene alone weighs 137 KB).
- **The install command** is the README's, written once in `build.py` (`INSTALL`): change both together. The page shows it in two
  places only: its own block (`#cmd-install`) and the agent prompt (`#cmd-prompt`), which `build.py` builds from it (`PROMPT`).
- **The agent prompt** is `PROMPT` in `build.py`, English only on both languages, shown in full above "Or by hand", drawn line by line (a numbered line wraps under its text; `--language`, the other flags and `| sh` are never cut) and copied as
  shown: the build checks that the `<code>` of `#cmd-prompt` holds only the `<span>`s of those lines and that its text is `PROMPT`. Any change to it goes through the guards
  (no agent name, no retired word, no URL outside the list) and updates its lines in `traceabilite.md`.
- **og.png** (1200 × 630) is committed, not built: after a change to `src/og.html`, fill it as the build does (`build.fill`, its
  `{{CSS}}` being `base.css` and `hero.css`, with `data-curtain="still"` on `<html>`) and render it in a browser at 1200 × 630, then
  replace `src/og.png`. The build checks its size.
- **Traceability**: `traceabilite.md` ties each sentence of the page to its source in the product. A pull request that changes a
  sentence of the page, or a label of the console the preview shows, updates it in both languages.
