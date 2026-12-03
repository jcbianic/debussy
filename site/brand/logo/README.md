# Debussy's sign: *Clair de lune*

A crescent over a horizon, with its wake below. **The crescent opens to the left** (it is lit on the right): the curtain's moon in the
console opens the same way, and so does the terminal's banner. The interface's own moons (`i-lucide-moon`, 🌙, the system's dark mode)
open to the right or the top right: that opposite opening is what tells the sign from them at 16 px. Never mirror it.

`site/brand/logo/` is the **only source**. Each file shows correctly on its own (in a browser, in the README, in an `<img>`). Neither the
site's build nor the console redraws the sign.

| File | What it is for |
|---|---|
| `debussy-mark.svg` | The sign alone, 96 × 96, light colours. The sidebar's fallback image in the console (copy: `core/console/public/debussy-mark.svg`). |
| `debussy-mark-mono.svg` | The sign alone, black: one-colour print, stamps, anywhere the colours are not ours. |
| `debussy-mark-16.svg` | The sign on a 16-pixel grid, drawn pixel by pixel. The favicon of the site and of the console (copy: `core/console/public/debussy.svg`). Follows the system's light or dark scheme by itself. |
| `debussy-mark-32.svg` | The same on a 32-pixel grid, for the places that ask for 32. Same scheme switch. |
| `debussy-lockup.svg` | The sign and the word, for a light ground. The README and the site's header and footer. |
| `debussy-lockup-dark.svg` | The same, for a dark ground. |
| `debussy-lockup-mono.svg` | The same, black. |

## Colours

| | Light ground | Dark ground |
|---|---|---|
| The moon and its wake | vermillon `#cf4a33` | gold `#ffc96b` |
| The horizon and the word | ink `#1a1c3a` | cream `#f4ecd6` |

In the files, the moon is `class="moon"` and the horizon and the word `class="ink"`; a `<style>` gives them the colours above. The site's
build drops that `<style>` and gives the page's variables instead (`--moon`, `--ink`), so the sign follows the page's theme. A colour
written in a symbol that is neither fails the build.

## Sizes

- The lockup: 32 px high at least (its box is 349.83 × 103.3).
- The sign alone: 96 px and above; below, use `debussy-mark-32.svg` (32 px) or `debussy-mark-16.svg` (16 px, the least it holds at).
- The viewBoxes are written in the site's pages (`body-1.html`, `body-2.html`, `404.html`, `og.html`) and in `base.css`
  (`aspect-ratio`): redraw inside the same boxes.

## Copies in the console

The console serves two copies, since one file cannot serve both places: the favicon follows the system's theme, while the sidebar's disc
is light in every palette (gold would not read on it). Each copy is byte for byte the file it copies; a test (`core/tests/test_one_mark.py`)
keeps them so. Change the source, then the copy.
