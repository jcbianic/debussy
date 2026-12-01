# site/

The public page of Debussy, served by GitHub Pages at <https://jcbianic.github.io/debussy/> (workflow `.github/workflows/pages.yml`, on a
push to `main` or by hand). English and French on one page.

- **Build**: `python3 -I site/src/build.py` from the repository root (Python 3 alone, no dependency) writes `site/_site/`:
  `index.html`, `404.html`, `og.png`. Each page is one self-contained file: open `site/_site/index.html` from disk to preview it
  (`?lang=fr` or `#fr` forces French, `?shot=3` freezes the third shot of the preview).
- **Sources**: `src/` (head, bodies, CSS, script, icons, the embedded JetBrains Mono font, the 404, the share image and its drawing
  `og.html`). The logo is `brand/logo/` (v6a, *Le Fuseau*), its only copy: the build turns its SVGs into the page's symbols and favicon,
  and the product's README shows its lockups.
- **One address**: `BASE_URL` in `build.py`. The share tags (canonical, `og:*`, `twitter:*`) are absolute on it; the 404's way back is
  its path (`/debussy/`); everything else is a fragment or inlined, so the page holds under a sub-path.
- **Guards**: the build refuses any request the page would make (script, style sheet, font, image, frame, `fetch`, import), any URL
  outside its list (links to `github.com/jcbianic/debussy`, the install command, the share tags on `BASE_URL`), the agent's name
  outside the requirements, the retired words, and a page over 200 KB.
- **The install command** is the README's, written once in `build.py` (`INSTALL`): change both together.
- **og.png** (1200 × 630) is committed, not built: after a change to `src/og.html`, fill its placeholders as the build does and render
  it in a browser at 1200 × 630, then replace `src/og.png`. The build checks its size.
- **Traceability**: `traceabilite.md` ties each sentence of the page to its source in the product. A pull request that changes a
  sentence of the page, or a label of the console the preview shows, updates it in both languages.
