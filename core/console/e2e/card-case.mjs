// What a card's page must hold at every width, on real data: a board whose card has a long title, a thread, a questionnaire, two versions of a framing, a wide table, captures and the link of its pull request; and a card delivered. The e2e of the page (`card-page.e2e.test.mjs`) reads it.
import { mkdirSync, writeFileSync } from "node:fs";
import { join } from "node:path";
import { solid } from "./png.mjs";

export const BOARD = "crtpg1";   // an id of the emitted form, adopted below
export const TITLE = "Tunnel de commande : paiement en trois fois, sans frais et sans rupture du parcours";
const toml = (handler) => `[board]
name = "Boutique"
[[types]]
id = "work"
label = "Travail"
handler = "${handler}"
[[types.artifacts]]
id = "questions"
label = "Questions"
form = "questionnaire"
[[types.artifacts]]
id = "framing"
label = "Le cadrage"
[[types.artifacts]]
id = "plan"
label = "Le plan"
[[types.artifacts]]
id = "demo"
label = "Avant / Après"
form = "captures"
axes = { theme = ["clair", "sombre"] }
[[types.artifacts]]
id = "handover"
label = "La remise"
[[types.artifacts]]
id = "pr"
label = "La PR"
form = "link"
[[types.decisions]]
id = "framing"
label = "Cadrage"
on = ["framing"]
options = [{ id = "go", label = "Go", green = true }, { id = "revise", label = "Réviser", note = true }]
[[types.decisions]]
id = "validation"
label = "Validation"
on = ["demo"]
options = [{ id = "ok", label = "Validé", green = true }, { id = "fix", label = "Corriger", note = true }]
[[states]]
id = "framing"
label = "Cadrage"
[[states]]
id = "build"
label = "Construction"
when = [{ decision = "framing" }, { children = "ended" }]
[[states]]
id = "validation"
label = "À valider"
[[states]]
id = "done"
label = "Livrée"
end = "success"
when = [{ decision = "validation" }]
`;
const QUESTIONS = ["Quelle limite ?", "Quel message ?", "Quelle durée ?"].map((text, i) => `[[questions]]\nid = "q${i + 1}"\ntext = "${text}"\ncontext = "Le nombre d'essais avant de bloquer, et ce que lit le client. X garde le blocage actuel, Y l'allège."\noptions = [{ id = "x", label = "Option X" }, { id = "y", label = "Option Y" }]\n`).join("");
const PROSE = "Le mode sombre suit le réglage du système et reste modifiable depuis le compte. Le choix du client est gardé d'une visite à l'autre, et la page ne clignote pas au chargement.";
const FRAMING = `# Le cadrage\n\n${Array.from({ length: 14 }, (_, i) => `## Partie ${i + 1}\n\n${PROSE}\n\n- [ ] ${PROSE}\n`).join("\n")}`;
const HANDOVER = `# La remise\n\n${PROSE}\n\n## Écrans couverts\n\n| Écran | Message | Aide | Action principale |\n| --- | --- | --- | --- |\n| Commandes | Vous n'avez pas encore passé de commande | Elles paraissent ici dès la première | Voir la boutique |\n| Favoris | Aucun article gardé pour le moment | Touchez le cœur d'un article | Parcourir le catalogue |\n`;

const sleep = (ms) => new Promise((done) => setTimeout(done, ms));

/** `{ card, delivered }`, the ids of the two cards. */
export async function cardCase(instance) {
  const run = (...args) => {
    const r = instance.debussy(...args);
    if (r.status !== 0) throw new Error(`debussy ${args.join(" ")} : ${r.stderr}${r.stdout}`);
    return r.stdout;
  };
  const handler = JSON.parse(run("agent", "create", "--name", "Bach", "--json")).id;
  mkdirSync(join(instance.instance, "boards"), { recursive: true });
  writeFileSync(join(instance.instance, "boards", `${BOARD}.toml`), toml(handler));
  if (instance.adopt("board", BOARD).status !== 0) throw new Error("the board is not adopted");
  for (let i = 0; i < 100 && instance.debussy("board", "show", "--id", BOARD).status; i++) await sleep(200);
  const dir = join(instance.instance, "..", "depot");
  mkdirSync(dir, { recursive: true });
  const file = (name, text) => { writeFileSync(join(dir, name), text); return join(dir, name); };
  const make = (title) => String(JSON.parse(run("card", "create", "--board", BOARD, "--title", title, "--brief", PROSE, "--json")).id);
  const deposit = (card, type, ...rest) => run("card", "artifact", "--id", card, "--type", type, ...rest);
  const decide = (card, decision, option) => run("card", "decide", "--id", card, "--decision", decision, "--option", option, "--seen", String(JSON.parse(run("card", "show", "--id", card, "--json")).seen));
  const shots = (card) => {
    const files = [0, 1, 2].map((i) => ({ name: `ecran${i}.png`, key: i ? "panier" : "accueil", side: i === 1 ? "before" : "after" }));
    files.forEach((f, i) => writeFileSync(join(dir, f.name), solid(1200, 700, [60 + 50 * i, 90, 160])));
    const manifest = file("manifeste.toml", `commit = "c0ffee2"\n${files.map((f) => `[[shots]]\nfile = "${f.name}"\nkey = "${f.key}"\ndescription = "L'écran"\nexpect = "Il se lit"\nconfig = "theme=sombre"\nside = "${f.side}"\nref = "card-${card}"\n`).join("")}`);
    deposit(card, "demo", "--file", manifest, ...files.flatMap((f) => ["--file", join(dir, f.name)]));
  };
  const card = make(TITLE), delivered = make("Mode sombre de la boutique");
  for (const id of [card, delivered]) {
    deposit(id, "framing", "--file", file("cadrage.md", FRAMING));
    deposit(id, "framing", "--file", file("cadrage.md", `${FRAMING}\nEt le compte.\n`));
    decide(id, "framing", "go");
    run("card", "state", "--id", id, "--to", "build");
    deposit(id, "plan", "--file", file("plan.md", "# Le plan\n\nUne étape.\n"));
    deposit(id, "handover", "--file", file("remise.md", HANDOVER));
    deposit(id, "pr", "--url", "https://github.com/acme/boutique/pull/412");
    run("card", "state", "--id", id, "--to", "validation");
    shots(id);
  }
  decide(delivered, "validation", "ok");
  run("card", "state", "--id", delivered, "--to", "done");
  const asking = make("Limite de tentatives");
  deposit(asking, "questions", "--file", file("questions.toml", QUESTIONS));
  return { card, delivered, asking };
}
