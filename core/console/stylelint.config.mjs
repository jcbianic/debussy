// The console's stylelint, on app/assets/css/ (the only place where the look lives, with the CSS of the extensions' console layers): stylelint-config-standard, relaxed where it
// contradicts Tailwind 4 (@theme, @import "tailwindcss") or the theme's style (BEM block__elem--mod, --sk-* tokens, dense rules on one
// line). The project's rule: in components/ and in theme/styles/, no colour written out; everything goes through the palettes' var(--sk-*)
// tokens (theme/palettes/), where colours are written.
export default {
  extends: ["stylelint-config-standard"],
  rules: {
    "at-rule-no-unknown": [true, { ignoreAtRules: ["theme", "tailwind", "apply", "variant", "custom-variant", "utility", "source", "reference", "plugin", "config"] }],
    "import-notation": "string",
    "selector-class-pattern": ["^[a-z][a-z0-9]*(-[a-z0-9]+)*(__[a-z0-9]+(-[a-z0-9]+)*)?(--[a-z0-9]+(-[a-z0-9]+)*)?$", { message: "a class is written block, block__elem or block--mod (lower case, hyphens)" }],
    "custom-property-pattern": ["^(sk|ui|color|font|radius)-[a-z0-9-]+$|^sk-", { message: "a token is named --sk-*" }],
    // Formatting: the theme keeps its dense rules on one line and its short decimals (.1em).
    "declaration-empty-line-before": null,
    "at-rule-empty-line-before": null,
    "rule-empty-line-before": null,
    "comment-empty-line-before": null,
    "custom-property-empty-line-before": null,
    "color-hex-length": null,
    "alpha-value-notation": null,
    "color-function-notation": null,
    "color-function-alias-notation": null,
    "length-zero-no-unit": null,
    "shorthand-property-no-redundant-values": null,
    "value-keyword-case": ["lower", { ignoreProperties: ["/^--/"], camelCaseSvgKeywords: true }],
    "font-family-name-quotes": null,
    "media-feature-range-notation": null,
    "no-descending-specificity": null,
    // No animation that loops forever: the console stays open all day, and a loop draws every frame of it (under a style of glass, it
    // blurs again what lies behind on every frame: a whole core for a board whose cards run). A state that lasts is shown still.
    // No blur written out behind a panel: on macOS the window server draws it again on every frame the window changes (a scroll, a
    // polled read), up to 40 % of a core with the console open. A panel is translucent through --sk-glass, `none` unless a pulled style opts in.
    // No text under 11 px (its line height, after the `/`, aside).
    // No transition over .2 s, its delay counted, nor the move of a page (ADR 0126): what a gesture opens, folds or moves is half seen until it is over. An animation may last
    // longer on what is whole meanwhile (a flash, a beat), never to bring a thing or to take it away: the review. No smooth scroll: nothing shortens it.
    "declaration-property-value-disallowed-list": [{
      "/^font(-size)?$/": ["/(^|[^\\d./])(\\d|10)(\\.\\d+)?px/"],
      "/^animation(-iteration-count)?$/": ["/\\binfinite\\b/"],
      "/^(-webkit-)?backdrop-filter$/": ["/\\bblur\\(/"],
      "/^(transition(-duration|-delay)?|--sk-move(-fade)?)$/": [
        "/(^|[\\s,(])(\\d*[1-9]\\d*(\\.\\d+)?|0?\\.(2\\d*[1-9]\\d*|[3-9]\\d*))s\\b/", "/(^|[\\s,(])(2\\d[1-9]|2[1-9]\\d|[3-9]\\d\\d|\\d{4,})ms\\b/",
        "/(^|[\\s,(])\\d*\\.?\\d*[1-9]\\d*m?s\\b([^,(]|\\([^)]*\\))*\\s\\d*\\.?\\d*[1-9]\\d*m?s\\b/",   // one that lasts, then waits: a delay is for what has no duration (`visibility 0s .14s`)
      ],
      "scroll-behavior": ["smooth"],
    }, {
      message: (property) => (/^(transition|--sk-move)/.test(property)
        ? "no transition over .2 s, nor one that waits before it lasts: what a gesture opens, folds or moves is half seen until it is over"
        : property === "scroll-behavior"
        ? "no smooth scroll: it takes .3 to 1.5 s, by how far it goes, and nothing shortens it"
        : /^font/.test(property)
        ? "no text under 11 px; 12 px at least for a state, a lateness or a count"
        : /backdrop-filter$/.test(property)
        ? "no blur behind a panel: it is drawn again on every frame the window changes; write var(--sk-glass), which a style opts into"
        : "no animation that loops forever: a state that lasts (a run, a card at work) is shown still, it would draw every frame"),
    }],
    // No `:has()` whose subject's every child or descendant is styled (`.a:has(.b) > *`): with it, Chrome restyles the whole page on any
    // text the console changes (a tile's « depuis 12 min »), 4 000 elements and 20 ms every second on a board of 80 cards. Put an
    // attribute on the subject instead (`.a[data-b] > *`). The same of any element `:has()` leads to that has no class, id nor attribute of its own
    // (`> :not(.c)`, ` span`): Chrome keeps one list of what all the `:has()` may touch, so one such rule restyles every page's every such element.
    // Nor one on the shell or on a page that styles what they hold (`.page:has(.b) .c`): what comes or goes in a page, a count, an icon, restyles
    // far more than itself. The page says what it holds (`<AppPage data-fit="card">`), its stylesheet reads that.
    // No `::highlight()` of no ancestor, or of one every element has (`html`, `body`, `:root`): every element of every page is matched
    // against it at every restyle (four of them made a whole restyle of /boards twice as slow). Scope it to the block that paints the
    // highlight (`.source ::highlight(…)`).
    // No structural pseudo-class above a subject nothing names (`.a:last-child .b > :first-child`): every element is matched against it, so Chrome minds the ends of every
    // element, and what comes or goes at one (the bar of an arrival, in <main>) restyles all that its neighbour holds: 4 900 elements on a board. The component says which is
    // the last (`.b[data-last] > :last-child`).
    // Nor under an attribute of the page or of the shell (`.page[data-compact] .b > :not(.c)`): a scroll or a fold that writes it restyles the whole page. It hangs on the part's own
    // attribute (`.page-head[data-tight]`). Three are free to: `data-head`, which never changes, `data-fit`, which styles so on a phone alone, and `data-alone`, which hides the page whole.
    // No bare `[data-state]`: Reka sets it on every trigger (a sidebar link with a tooltip, a dialog's button), which would take the look meant for one block.
    "selector-disallowed-list": [[
      "/:has\\(.*\\)[^,]*[\\s>+~]\\*/",
      "/:has\\(.*\\)[^,()]*[\\s>+~](:not\\(|[a-z][a-z0-9]*(:[^\\s>+~,]*)?\\s*(,|$))/",
      "/\\.(shell|page)(\\[[^\\]]*\\])*:has\\(.*\\)\\s+[^\\s,]/",
      "/(^|,)\\s*((html|body|:root)\\s*[\\s>]\\s*)?\\*?::highlight\\(/",
      "/:(first|last|only|nth)-[^,]*[\\s>+~](\\*|:(not|first|last|only|nth)[^\\s>+~,]*)\\s*(,|$)/",
      "/\\.(shell|page)\\[data-(?!head|fit|alone)[^,]*[\\s>+~](\\*|:(not|first|last|only|nth)[^\\s>+~,]*)\\s*(,|$)/",
      "/(^|,)(?![^(]*\\))[^.,]*\\[data-state/",
    ], {
      message: (selector) => (/(^|,)(?![^(]*\))[^.,]*\[data-state/.test(selector)
        ? "no `[data-state]` without a class before it: Reka writes that attribute on every trigger of a tooltip, a popover or a dialog; scope it (`.pill[data-state=…]`)"
        : /::highlight\(/.test(selector)
        ? "no `::highlight()` of no ancestor (nor under html, body, :root): every element is matched against it at every restyle; scope it to the block that paints it (`.source ::highlight(…)`)"
        : /:(first|last|only|nth)-[^,]*[\s>+~](\*|:(not|first|last|only|nth)[^\s>+~,]*)\s*(,|$)/.test(selector)
        ? "no `:first-child`, `:last-child` or `:nth-child()` above a subject nothing names: what comes or goes at an end restyles all that its neighbour holds; the component says it (`.b[data-last] > :last-child`)"
        : /\.(shell|page)\[data-/.test(selector) && !/:has\(/.test(selector)
        ? "no `> :not(…)`, `*` or `:first-child` under an attribute of the page or of the shell: writing it restyles the whole page; hang it on the part's own attribute (`.page-head[data-tight] .b > :not(.c)`)"
        : "no `:has(…) > *`, nor `> :not(…)`, nor a bare tag, nor `.page:has(…) .part`: Chrome restyles far more than what changed; name what is styled by its class, or put an attribute on the subject (`.a[data-b] > *`)"),
    }],
  },
  overrides: [
    {
      // the CSS of an extension's console layer, declared by the layer (ADR 0057, D11), is held to the same: the palettes' tokens alone
      files: ["app/assets/css/components/**/*.css", "app/assets/css/theme/styles/**/*.css", "e2e/probe/**/*.css", "../../extensions/*/debussy_*/console/**/*.css"],
      rules: {
        "color-no-hex": [true, { message: "a colour is written only in theme/palettes/: here, a var(--sk-*) token of the palettes" }],
        "color-named": ["never", { message: "a colour is written only in theme/palettes/: here, a var(--sk-*) token of the palettes" }],
        "function-disallowed-list": [["rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch"], { message: "a colour is written only in theme/palettes/: here, a var(--sk-*) token of the palettes" }],
      },
    },
  ],
};
