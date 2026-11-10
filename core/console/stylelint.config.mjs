// The console's stylelint, on app/assets/css/ (the only place where the look lives): stylelint-config-standard, relaxed where it
// contradicts Tailwind 4 (@theme, @import "tailwindcss") or the theme's style (BEM block__elem--mod, --sk-* tokens, dense rules on one
// line). The project's rule: in components/, no colour written out; everything goes through the skins' var(--sk-*) tokens
// (theme/skins/).
export default {
  extends: ["stylelint-config-standard"],
  rules: {
    "at-rule-no-unknown": [true, { ignoreAtRules: ["theme", "tailwind", "apply", "variant", "custom-variant", "utility", "source", "reference", "plugin", "config"] }],
    "import-notation": "string",
    "selector-class-pattern": ["^[a-z][a-z0-9]*(-[a-z0-9]+)*(__[a-z0-9]+(-[a-z0-9]+)*)?(--[a-z0-9]+(-[a-z0-9]+)*)?$", { message: "a class is written block, block__elem or block--mod (lower case, hyphens)" }],
    "custom-property-pattern": ["^(sk|ui|color|font|radius)-[a-z0-9-]+$|^sk-", { message: "a token is named --sk-* (skin)" }],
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
    // No animation that loops forever: the console stays open all day, and a loop draws every frame of it (under a skin of glass, it
    // blurs again what lies behind on every frame: a whole core for a board whose cards run). A state that lasts is shown still.
    "declaration-property-value-disallowed-list": [{ "/^animation(-iteration-count)?$/": ["/\\binfinite\\b/"] }, {
      message: "no animation that loops forever: a state that lasts (a run, a card at work) is shown still, it would draw every frame",
    }],
  },
  overrides: [
    {
      files: ["app/assets/css/components/**/*.css"],
      rules: {
        "color-no-hex": [true, { message: "no colour written out in a component: a var(--sk-*) token of the skins (theme/skins/)" }],
        "color-named": ["never", { message: "no named colour in a component: a var(--sk-*) token of the skins (theme/skins/)" }],
        "function-disallowed-list": [["rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch"], { message: "no literal colour in a component: a var(--sk-*) token of the skins (theme/skins/)" }],
      },
    },
  ],
};
