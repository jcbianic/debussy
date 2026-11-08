// stylelint de la console, sur app/assets/css/ (le seul endroit où vit le look) : stylelint-config-standard, assoupli là où il contredit
// Tailwind 4 (@theme, @import "tailwindcss") ou le style du thème (BEM bloc__elem--mod, jetons --sk-*, règles denses sur une ligne).
// La règle du projet : dans components/, aucune couleur en dur ; tout passe par les jetons var(--sk-*) des skins (theme/skins/).
export default {
  extends: ["stylelint-config-standard"],
  rules: {
    "at-rule-no-unknown": [true, { ignoreAtRules: ["theme", "tailwind", "apply", "variant", "custom-variant", "utility", "source", "reference", "plugin", "config"] }],
    "import-notation": "string",
    "selector-class-pattern": ["^[a-z][a-z0-9]*(-[a-z0-9]+)*(__[a-z0-9]+(-[a-z0-9]+)*)?(--[a-z0-9]+(-[a-z0-9]+)*)?$", { message: "une classe s'écrit bloc, bloc__elem ou bloc--mod (minuscules, tirets)" }],
    "custom-property-pattern": ["^(sk|st|ui|color|font|radius)-[a-z0-9-]+$|^(sk|st)-", { message: "un jeton s'appelle --sk-* (skin) ou --st-* (étape)" }],
    // Mise en forme : le thème garde ses règles denses sur une ligne et ses décimales courtes (.1em).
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
  },
  overrides: [
    {
      files: ["app/assets/css/components/**/*.css"],
      rules: {
        "color-no-hex": [true, { message: "pas de couleur en dur dans un composant : un jeton var(--sk-*) des skins (theme/skins/)" }],
        "color-named": ["never", { message: "pas de couleur nommée dans un composant : un jeton var(--sk-*) des skins (theme/skins/)" }],
        "function-disallowed-list": [["rgb", "rgba", "hsl", "hsla", "hwb", "lab", "lch", "oklab", "oklch"], { message: "pas de couleur littérale dans un composant : un jeton var(--sk-*) des skins (theme/skins/)" }],
      },
    },
  ],
};
