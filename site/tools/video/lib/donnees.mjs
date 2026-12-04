// What the demo instance holds, per language: the board « Debussy » (the cycle of the product's e2e/demo/workflow.demo.mjs), its agents
// (composers' names; their faces are given to tourner.mjs, --avatars) and fictional cards. The Director creates one on camera (`fresh`), whose handler frames it; another
// (`checked`) waits at « To validate » with its screenshots and the diff of its branch, in a git repository made for the shoot (lib/semer.mjs).
// Everything here is fiction written for the video.

export const BOARD = "rr0xwy";
export const STEWARD = "wp8tsr";

/** id -> [name, face]: the faces are <avatars>/<face>.png, given at the shoot. */
export const AGENTS = {
  nv44jn: ["Beethoven", "beethoven"], e3vfdd: ["Bach", "bach"], d2sxs8: ["Schubert", "schubert"], bzqavy: ["Clara Schumann", "clara-schumann"],
  nnr11q: ["Chopin", "chopin"], d7tkfy: ["Farrenc", "louise-farrenc"], xm7fc1: ["Vivaldi", "vivaldi"], f411hp: ["Lili Boulanger", "lili-boulanger"],
  g22xge: ["Tchaïkovski", "tchaikovsky"], [STEWARD]: ["Verdi", "verdi"],
};

const L = {
  fr: {
    description: "Faire évoluer le produit Debussy : cadrage, verdict, construction, démo, validation, atterrissage par PR, livraison.",
    states: { framing: "Cadrage", go: "En attente du Go", plan: "Plan", implement: "Implémentation", review: "Revue", proof: "Preuve", validation: "À valider", landing: "Atterrissage", delivered: "Livrée", closed: "Fermée" },
    columns: { frame: "Cadrage", build: "Construction", ship: "Livraison" },
    artifacts: { framing: "Le cadrage", "build-plan": "Le plan de construction", pr: "La PR", review: "La revue", screens: "Les captures", demo: "La démo" },
    decisions: { framing: ["Verdict de cadrage", "Go", "Réviser le cadrage"], validation: ["Validation", "Validé", "Corriger"] },
    fresh: ["Épingler une carte en tête de sa colonne", "Une carte urgente se perd au milieu de sa colonne : l'épingler la garde en tête."],
    checked: ["Le board en thème sombre", "Le board suit le thème sombre de la console."],
    shot: { description: "Le board", expect: "Les colonnes et les cartes restent lisibles en thème sombre." },
    zone: "Les cartes se confondent avec la colonne : un cran plus clair.",
    line: "Ici aussi, la variable du thème plutôt qu'une couleur en dur.",
    against: "Non : l'épingle reste tant que je ne la retire pas.",
    revise: "Revoir P4 : l'épingle ne part pas seule.",
    fix: "Deux retours : la zone sur la capture et la ligne de la diff.",
    others: [
      ["Le masquage des boards", "Masquer un board de la barre sans le fermer."],
      ["Clore une conversation depuis l'accueil", "Clore une conversation sans quitter l'accueil."],
      ["Les gates d'une carte dans son rail", "Le rail de la carte dit quelles gates sont ouvertes."],
      ["Le flux des états d'un board", "Voir qui intervient à chaque état d'un board."],
      ["La console en français et en anglais", "La console parle français et anglais."],
    ],
  },
  en: {
    description: "Evolve the Debussy product: framing, verdict, build, demo, validation, landing by PR, delivery.",
    states: { framing: "Framing", go: "Waiting for the Go", plan: "Plan", implement: "Implementation", review: "Review", proof: "Proof", validation: "To validate", landing: "Landing", delivered: "Delivered", closed: "Closed" },
    columns: { frame: "Framing", build: "Build", ship: "Delivery" },
    artifacts: { framing: "The framing", "build-plan": "The build plan", pr: "The PR", review: "The review", screens: "The screenshots", demo: "The demo" },
    decisions: { framing: ["Framing verdict", "Go", "Revise the framing"], validation: ["Validation", "Validated", "Fix"] },
    fresh: ["Pin a card at the top of its column", "An urgent card gets lost in the middle of its column: pinning it keeps it on top."],
    checked: ["The board in dark theme", "The board follows the console's dark theme."],
    shot: { description: "The board", expect: "Columns and cards stay readable in dark theme." },
    zone: "The cards blend into the column: one step lighter.",
    line: "Here too, the theme's variable rather than a hard-coded colour.",
    against: "No: the pin stays until I remove it.",
    revise: "Rework P4: the pin does not go by itself.",
    fix: "Two notes: the zone on the screenshot and the line of the diff.",
    others: [
      ["Hiding boards", "Hide a board from the bar without closing it."],
      ["Close a conversation from the home page", "Close a conversation without leaving the home page."],
      ["A card's gates in its rail", "The card's rail says which gates are open."],
      ["A board's state flow", "See who steps in at each state of a board."],
      ["The console in French and English", "The console speaks French and English."],
    ],
  },
};

/** Where each of the other cards stands when the shoot starts, with its PR's number. */
export const OTHERS_PATH = [["implement", 87], ["review", 91], ["proof", 94], ["plan", 96], ["landing", 82]];

export function text(lang) { return L[lang]; }

/** The board's file, in the language of the shoot. */
export function boardToml(lang) {
  const t = L[lang], q = (l) => `[${l.map((x) => `"${x}"`).join(", ")}]`;
  const states = [
    ["framing", ["go"], "", ["bzqavy", "nnr11q"]], ["go", ["framing"], 'when = { artifact = "framing" }', []],
    ["plan", ["framing", "go"], 'when = { decision = "framing" }', ["d7tkfy"]],
    ["implement", ["plan", "review", "validation"], 'when = [{ decision = "framing" }, { artifact = "build-plan" }]', ["xm7fc1"]],
    ["review", ["implement"], 'when = { artifact = "pr" }', ["f411hp"]], ["proof", ["review"], 'when = { artifact = "review" }', ["g22xge"]],
    ["validation", ["proof"], 'demandable = ["demo"]', []],
    ["landing", ["validation"], 'when = [{ decision = "validation" }, { artifact = "pr" }]\nsteward = { agents = "d2sxs8", brief = "Atterrit." }', []],
    ["delivered", ["landing"], 'when = { children = "ended" }\nend = "success"', []],
    ["closed", ["framing", "go", "plan", "implement", "review", "proof", "validation", "landing"], 'end = "failure"', []],
  ];
  const decision = (id, on, [label, yes, no], ok, fix) =>
    `[[types.decisions]]\nid = "${id}"\nlabel = "${label}"\non = ["${on}"]\noptions = [{ id = "${ok}", label = "${yes}", green = true }, { id = "${fix}", label = "${no}", note = true }]\n`;
  return `[board]
name = "Debussy"
description = "${t.description}"
icon = "music"
color = "orange"
recruits = ${q(["nnr11q", "xm7fc1", "d7tkfy", "bzqavy", "f411hp", "g22xge"])}
steward = { agents = "nv44jn", brief = "Steward." }
${states.map(([id, from, extra, recruits]) => `[[states]]\nid = "${id}"\nlabel = "${t.states[id]}"\n${from.length ? `from = ${q(from)}\n` : ""}${extra}\n${recruits.length ? `recruits = ${q(recruits)}\n` : ""}`).join("")}
${Object.entries({ frame: ["framing", "go"], build: ["plan", "implement", "review", "proof"], ship: ["validation", "landing", "delivered", "closed"] })
    .map(([id, s]) => `[[columns]]\nid = "${id}"\nlabel = "${t.columns[id]}"\nstates = ${q(s)}\n`).join("")}
[[types]]
id = "work"
handler = { agents = "e3vfdd", brief = "Orchestre." }
${Object.entries(t.artifacts).map(([id, label]) => `[[types.artifacts]]\nid = "${id}"\nlabel = "${label}"\n${id === "pr" ? 'form = "link"\n' : id === "screens" ? 'form = "captures"\n' : ""}`).join("")}
${decision("framing", "framing", t.decisions.framing, "go", "revise")}
${decision("validation", "demo", t.decisions.validation, "ok", "fix")}`;
}
