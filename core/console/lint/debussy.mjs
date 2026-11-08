// Les règles d'architecture de la console, tenues par ESLint (eslint.config.mjs) :
//   - un composant présente : il ne lit, ne relit, n'agit ni ne navigue (c'est la page qui orchestre) ;
//   - la coque (app/) ne nomme aucune brique, sauf le layout, racine de composition du front ;
//   - une couche (layers/<brique>/) n'importe rien d'une autre couche, la coque rien d'une couche ;
//   - une page de brique se dessine dans <AppPage> (en-tête, contenu, rail en slots) : la coque tient sa largeur, son en-tête, son rail ;
//   - le look vit dans app/assets/css/ : ni <style> ni classe utilitaire dans un .vue.
// Les briques sont lues dans layers/ : une nouvelle couche est couverte sans toucher à ce fichier.
import { readdirSync } from "node:fs";
import { dirname, relative, resolve, sep } from "node:path";
import { fileURLToPath } from "node:url";

export const ROOT = resolve(dirname(fileURLToPath(import.meta.url)), "..");

/** Les briques : un dossier par couche dans layers/. */
export const BRICKS = readdirSync(resolve(ROOT, "layers"), { withFileTypes: true }).filter((d) => d.isDirectory()).map((d) => d.name);
const Cap = (s) => s[0].toUpperCase() + s.slice(1);

/** Les appels qui ont un effet : lire la passerelle, relire, agir, naviguer. */
export const EFFECTS = ["$fetch", "useFetch", "useLazyFetch", "useAsyncData", "useLazyAsyncData", "useNuxtData", "refreshNuxtData", "clearNuxtData",
  "navigateTo", "useRouter", "usePolling", "useAct"];
const BRICK_CALL = `CallExpression[callee.name=/^use(${BRICKS.map(Cap).join("|")})/]`;
const EFFECT_CALL = `CallExpression[callee.name=/^(${EFFECTS.map((e) => e.replace("$", "\\$")).join("|")})$/]`;

const PRESENT = "un composant présente : props en entrée, événements en sortie ; c'est la page qui orchestre (lecture, actes, navigation)";
const SHELL = "la coque ne nomme aucune brique : seul app/layouts/default.vue compose leurs entrées";

export const presenterSyntax = [
  { selector: EFFECT_CALL, message: PRESENT },
  { selector: BRICK_CALL, message: PRESENT },
];
export const shellSyntax = [{ selector: BRICK_CALL, message: SHELL }];

const FRAME = "une page se dessine dans <AppPage> : titre, méta, actions, contenu et rail en slots ; la coque tient sa largeur, son en-tête et son rail";
export const pageSyntax = [
  { selector: "VElement[name='template'][parent.type='VDocumentFragment'] > VElement:not([rawName='AppPage'])", message: FRAME },
  { selector: "VElement[rawName='BasePageHeader']", message: FRAME },
];

/** Les préfixes des classes utilitaires de Tailwind : le look se décrit dans app/assets/css/, pas dans un gabarit. */
export const UTILITY_CLASSES = [
  "/^-?(m|p)[trblxyse]?-/", "/^(w|h|min-w|min-h|max-w|max-h|size)-/", "/^(gap|space)(-[xy])?-/",
  "/^(text|bg|from|via|to|fill|stroke|ring|divide|opacity|decoration|accent|caret|placeholder)-/",
  "/^(font|leading|tracking|line-clamp|indent|align|whitespace|break|hyphens)-/",
  "/^(flex|grid|col|row|order|basis|grow|shrink|justify|items|content|self|place|auto-cols|auto-rows|grid-cols|grid-rows)(-|$)/",
  "/^(inline-flex|inline-grid|inline-block|inline|block|hidden|contents|flow-root)$/", "/^(rounded|border|shadow|outline)(-|$)/",
  "/^(absolute|relative|fixed|sticky|static)$/", "/^(top|right|bottom|left|inset|z)-/",
  "/^(overflow|overscroll|object|cursor|select|pointer-events|transition|duration|ease|delay|animate|scale|rotate|translate|skew|origin)-/",
  "/^(truncate|uppercase|lowercase|capitalize|italic|underline|antialiased)$/", "/^[a-z0-9-]+:/",
];

/** À qui appartient un chemin : une brique (`session`), la coque (`shell`), ou rien d'autre de la console (null). */
function owner(path) {
  const rel = relative(ROOT, path).split(sep);
  if (rel[0] === "layers" && rel[1]) return rel[1];
  if (rel[0] === "app") return "shell";
  return null;
}

/** La cible d'un import, en chemin absolu, quand elle est dans la console (relatif, ~~/, @@/), sinon null. */
function target(source, file) {
  if (source.startsWith(".")) return resolve(dirname(file), source);
  const m = /^(~~|@@)\/(.*)$/.exec(source);
  return m ? resolve(ROOT, m[2]) : null;
}

const layerBoundary = {
  meta: { type: "problem", docs: { description: "une couche n'importe rien d'une autre couche, la coque rien d'une couche" }, schema: [],
    messages: { other: "une couche n'importe rien de la couche « {{to}} » : passez par la passerelle ou par un composant base/",
                shell: "la coque n'importe rien d'une couche (« {{to}} ») : seul le layout compose les briques, par leurs composables" } },
  create(context) {
    const file = context.filename;
    const from = owner(file);
    const check = (node) => {
      const src = node.source;
      if (!src || src.type !== "Literal" || typeof src.value !== "string") return;
      const t = target(src.value, file);
      const to = t && owner(t);
      if (!to || to === "shell" || to === from) return;
      context.report({ node: src, messageId: from === "shell" ? "shell" : "other", data: { to } });
    };
    return { ImportDeclaration: check, ImportExpression: check, ExportNamedDeclaration: check, ExportAllDeclaration: check };
  },
};

export const plugin = { meta: { name: "debussy" }, rules: { "layer-boundary": layerBoundary } };
