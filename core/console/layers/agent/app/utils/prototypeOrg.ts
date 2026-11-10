// PROTOTYPE, throwaway (docs/research/agents-identites-et-organisation.md): made-up data for the Organisation page and an agent's page,
// in the words the exploration proposes: an agent is an identity (a face, a persona, instructions, permissions), an assignment is an agent
// given to an owner for a function. Nothing here reads the gateway; the faces are drawn here as SVG images, standing for the images of the
// instance's repository (`agents/<id>.toml`, `face = "imagery/<id>.svg"`).

export type ProtoOutcome = "success" | "failure" | "running" | "awaits" | "abandoned" | "relieved";

export interface ProtoDepartment { id: string; label: string; tint: string }

export interface ProtoVersion { id: string; date: string; note: string; assignments: number; success: number | null; cost: number | null }

export interface ProtoAgent {
  id: string;
  name: string;
  face: string;
  department: string;
  reportsTo: string | null;   // null: the Director
  kind: string | null;   // its function: the kind of post it may hold (Board Master, Orchestrateur…); none: it takes delegations only
  functions: string[];   // its posts (« Board Master · dev ») and its delegations
  boards: string[];
  model: string;
  effort: string;
  tagline: string;
  personality: string;
  instructions: string;
  skills: string[];
  allowedTools: string[] | null;   // null: every tool
  disallowedTools: string[];
  file: string;
  completedBy: string | null;   // a board that completes the agent, and what it changes
  version: string;
  versions: ProtoVersion[];
  alternatives: string[];
  relay: boolean;   // a master: its assignments are reliefs (relèves), the post handing over when the context fills
  stats: { active: number; total: number; cost30: number; success: number | null; medianHours: number | null; interventions: number | null; costPerCard: number | null };
}

export interface ProtoAssignment {
  id: number;
  agent: string;
  owner: string;   // its key: card:128, board:dev, lane:4, instance:<id>, assignment:<id>
  ownerLabel: string;
  board: string;
  fn: string;
  version: string;
  born: string;
  hours: number;
  cost: number;
  outcome: ProtoOutcome;
  sessions: number;
  interventions: number;
  lesson?: string;   // what the agent drew from it when asked to learn
  relief?: number;   // a relief that ended: how full its context was when the post handed over
}

export const PROTO_DEPARTMENTS: ProtoDepartment[] = [
  { id: "direction", label: "Direction", tint: "violet" },
  { id: "produit", label: "Produit", tint: "orange" },
  { id: "tech", label: "Tech", tint: "teal" },
  { id: "qualite", label: "Qualité", tint: "pink" },
  { id: "plateforme", label: "Plateforme", tint: "blue" },
];

// ----------------------------------------------------------------------------------------------------------------------------- faces

type Hair = "short" | "side" | "long" | "bun" | "bald" | "curly" | "wavy" | "bob";
interface Face { bg: string; skin: string; hair: string; style: Hair; beard?: "mustache" | "beard" | "goatee"; glasses?: boolean; suit: string; shirt?: string }

const svg = (body: string) => `data:image/svg+xml;utf8,${encodeURIComponent(`<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120">${body}</svg>`)}`;

const HAIR_BACK: Partial<Record<Hair, (c: string) => string>> = {
  long: (c) => `<path d="M33 52 C 30 92, 38 104, 46 102 L74 102 C 82 104, 90 92, 87 52 Z" fill="${c}"/>`,
  bob: (c) => `<path d="M34 50 C 32 78, 36 84, 44 84 L76 84 C 84 84, 88 78, 86 50 Z" fill="${c}"/>`,
  bun: (c) => `<circle cx="60" cy="25" r="11" fill="${c}"/>`,
};
const HAIR_TOP: Record<Hair, (c: string) => string> = {
  short: (c) => `<path d="M38 52 C 35 30, 48 24, 60 24 C 74 24, 86 30, 82 52 C 79 41, 71 36, 60 36 C 50 36, 41 41, 38 52 Z" fill="${c}"/>`,
  side: (c) => `<path d="M37 54 C 34 30, 50 22, 64 24 C 79 26, 87 37, 83 54 C 81 42, 73 34, 55 37 C 47 39, 41 45, 37 54 Z" fill="${c}"/>`,
  long: (c) => `<path d="M36 58 C 33 28, 50 22, 62 24 C 78 26, 89 36, 84 60 C 81 44, 74 37, 60 37 C 47 39, 40 46, 36 58 Z" fill="${c}"/>`,
  bob: (c) => `<path d="M36 58 C 33 28, 50 22, 62 24 C 78 26, 89 36, 84 58 C 80 42, 66 40, 52 38 C 44 40, 39 48, 36 58 Z" fill="${c}"/>`,
  bun: (c) => `<path d="M38 52 C 36 32, 48 30, 60 30 C 72 30, 84 32, 82 52 C 79 42, 71 38, 60 38 C 49 38, 41 42, 38 52 Z" fill="${c}"/>`,
  bald: (c) => `<path d="M37 60 C 36 48, 39 43, 43 41 L43 60 Z M83 60 C 84 48, 81 43, 77 41 L77 60 Z" fill="${c}"/>`,
  curly: (c) => [[40, 44, 8], [46, 34, 9], [56, 28, 9], [66, 28, 9], [75, 34, 9], [81, 44, 8], [38, 54, 6], [82, 54, 6]].map(([x, y, r]) => `<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`).join(""),
  wavy: (c) => `<path d="M36 56 C 30 34, 44 20, 60 22 C 78 22, 92 34, 84 56 C 82 46, 76 40, 68 42 C 62 36, 54 36, 48 42 C 42 40, 37 46, 36 56 Z" fill="${c}"/>`,
};

function person(f: Face): string {
  const beard = f.beard === "beard"
    ? `<path d="M38 56 C 39 82, 50 88, 60 88 C 70 88, 81 82, 82 56 C 80 72, 72 79, 60 79 C 48 79, 40 72, 38 56 Z" fill="${f.hair}"/>`
    : f.beard === "goatee" ? `<path d="M53 74 Q 60 88 67 74 Q 60 79 53 74 Z" fill="${f.hair}"/>` : "";
  const mustache = f.beard ? `<path d="M50 68 Q 55 63 60 67 Q 65 63 70 68 Q 65 71 60 69.5 Q 55 71 50 68 Z" fill="${f.hair}"/>` : "";
  const glasses = f.glasses
    ? `<g fill="none" stroke="#2b2522" stroke-width="1.8"><circle cx="51" cy="56" r="6.5"/><circle cx="69" cy="56" r="6.5"/><path d="M57.5 56 L62.5 56"/></g>` : "";
  return svg([
    `<rect width="120" height="120" fill="${f.bg}"/>`,
    HAIR_BACK[f.style]?.(f.hair) ?? "",
    `<path d="M12 120 C 16 94, 38 85, 60 85 C 82 85, 104 94, 108 120 Z" fill="${f.suit}"/>`,
    `<path d="M49 86 L60 102 L71 86 Z" fill="${f.shirt ?? "#f4f1ec"}"/>`,
    `<rect x="52" y="70" width="16" height="19" rx="7" fill="${f.skin}"/><rect x="52" y="76" width="16" height="6" fill="#000" opacity=".07"/>`,
    `<ellipse cx="38" cy="57" rx="4" ry="6" fill="${f.skin}"/><ellipse cx="82" cy="57" rx="4" ry="6" fill="${f.skin}"/>`,
    `<ellipse cx="60" cy="55" rx="22" ry="26" fill="${f.skin}"/>`,
    HAIR_TOP[f.style](f.hair),
    `<path d="M46 49 Q 51 46 55 49 M65 49 Q 69 46 74 49" stroke="${f.hair}" stroke-width="2.2" fill="none" stroke-linecap="round"/>`,
    `<circle cx="51" cy="56" r="2.4" fill="#2a2320"/><circle cx="69" cy="56" r="2.4" fill="#2a2320"/>`,
    `<path d="M60 58 Q 63 64 58.5 65" stroke="#000" stroke-opacity=".25" stroke-width="1.6" fill="none" stroke-linecap="round"/>`,
    `<ellipse cx="47" cy="65" rx="4" ry="2.4" fill="#e06a5a" opacity=".18"/><ellipse cx="73" cy="65" rx="4" ry="2.4" fill="#e06a5a" opacity=".18"/>`,
    beard,
    mustache,
    `<path d="M53.5 72 Q 60 76.5 66.5 72" stroke="#7a3b2e" stroke-width="2" fill="none" stroke-linecap="round"/>`,
    glasses,
  ].join(""));
}

// Two agents with a logo for a face rather than a person.
const METRONOME = svg(`<rect width="120" height="120" fill="#2c2733"/><path d="M40 100 L52 24 L68 24 L80 100 Z" fill="#e8b4c8"/><path d="M46 84 L74 84" stroke="#2c2733" stroke-width="3"/>`
  + `<path d="M60 92 L82 36" stroke="#2c2733" stroke-width="4" stroke-linecap="round"/><circle cx="75" cy="54" r="6" fill="#2c2733"/><rect x="36" y="98" width="48" height="6" rx="2" fill="#e8b4c8"/>`);
const SIGNAL = svg(`<rect width="120" height="120" fill="#16263d"/><circle cx="60" cy="60" r="10" fill="#8fb7f2"/>`
  + `<g fill="none" stroke="#8fb7f2" stroke-width="5" stroke-linecap="round"><path d="M42 42 A 26 26 0 0 0 42 78"/><path d="M78 42 A 26 26 0 0 1 78 78"/><path d="M30 30 A 42 42 0 0 0 30 90" opacity=".6"/><path d="M90 30 A 42 42 0 0 1 90 90" opacity=".6"/></g>`);

// ---------------------------------------------------------------------------------------------------------------------------- agents

const RAVEL_INSTRUCTIONS = `Tu veilles sur le board **dev** : ses cartes, leur file, ce qui bloque.

- Chaque matin, relis le journal du board et les cartes qui attendent ; note ce que tu vois en une ligne.
- Une carte qui tourne en rond depuis deux relances : dis-le au Directeur, avec ce que tu proposes.
- Tu ne codes pas. Tu délègues à **Satie** ou à **Poulenc** (ils orchestrent les cartes), et à **Lili** pour une relecture.
- Une carte se ferme sur une PR mergée, jamais sur une promesse.

### Ce que tu as appris (v3)
- Une carte de plus de 400 lignes se découpe avant de partir, pas après.
- Le Directeur répond plus vite à une question fermée (oui / non, A / B) qu'à une question ouverte.`;

const SATIE_INSTRUCTIONS = `Tu orchestres une carte du board **dev**, de son cadrage à sa PR.

- Commence par relire la carte et son type ; écris ton plan en trois lignes dans le journal.
- Délègue l'écriture du code à une sous-session par étape ; relis chaque diff avant de passer à la suivante.
- Dépose la PR comme artefact, demande la décision de merge, ne merge jamais toi-même.
- Peu de mots. Une question au Directeur seulement quand rien d'autre ne tranche.`;

const POULENC_INSTRUCTIONS = `Tu orchestres une carte du board **dev**, de son cadrage à sa PR.

- Relis la carte, son type et les cartes voisines ; écris ton plan, ses risques et ce qui le prouvera.
- Écris les tests d'abord (\`/tdd\`), puis le code ; fais relire par **Lili** avant de déposer la PR.
- Dépose la PR comme artefact, demande la décision de merge, ne merge jamais toi-même.
- Dis où en est la carte à chaque étape : le Directeur doit pouvoir la lire sans t'ouvrir.`;

const GENERIC = (what: string) => `${what}

- Relis ce qu'on te confie avant d'agir ; écris ton plan dans le journal de ton owner.
- Ce que tu ne peux pas trancher, demande-le au Directeur par une décision, avec ta recommandation.
- Ne touche à rien hors de ton périmètre.`;

interface Seed {
  id: string; name: string; face: string; department: string; reportsTo: string | null; kind: string | null; functions: string[]; boards: string[]; model: string; effort: string;
  tagline: string; personality: string; instructions: string; skills: string[]; allowedTools: string[] | null; disallowedTools: string[]; completedBy?: string;
  versions: ProtoVersion[]; active: number; total: number; cost30: number; success: number | null; medianHours: number | null; interventions: number | null; relay?: boolean;
}

const SEEDS: Seed[] = [
  {
    id: "boulanger", name: "Nadia Boulanger", department: "direction", reportsTo: null, kind: "Instance Master", functions: ["Instance Master"], boards: [], model: "opus", effort: "high",
    face: person({ bg: "#ddd3f2", skin: "#f1c9ab", hair: "#5b4a42", style: "bun", glasses: true, suit: "#3b3550" }),
    tagline: "Tient l'instance, ouvre un sujet par question du Directeur.",
    personality: "Exigeante et calme. Elle pose une question avant d'en régler dix ; elle rend compte en peu de lignes et ne laisse rien en plan.",
    instructions: GENERIC("Tu es le master de l'instance : tu tiens ses fichiers, ses boards et ses agents, et tu ouvres un sous-agent par sujet que le Directeur te confie."),
    skills: ["domain-modeling", "writing-for-agents"], allowedTools: null, disallowedTools: [],
    versions: [{ id: "a41c", date: "2026-11-09", note: "Née avec l'ADR 0028", assignments: 5, success: null, cost: 18.4 }],
    active: 1, total: 5, cost30: 18.4, success: null, medianHours: 30, interventions: null, relay: true,
  },
  {
    id: "faure", name: "Gabriel Fauré", department: "produit", reportsTo: "boulanger", kind: "Board Master", functions: ["Board Master · produit"], boards: ["produit"], model: "opus", effort: "medium",
    face: person({ bg: "#f3dfc1", skin: "#efc3a0", hair: "#d9d4cc", style: "wavy", beard: "mustache", suit: "#5a4632" }),
    tagline: "Veille sur le board produit : ce qu'on construit, et pourquoi.",
    personality: "Doux, précis, attaché au pourquoi. Il refuse une carte dont on ne peut pas dire qui elle sert.",
    instructions: GENERIC("Tu veilles sur le board **produit** : le cadrage des idées, leur priorité, la trace de chaque décision."),
    skills: ["grilling", "research"], allowedTools: ["Bash(debussy *)", "Read", "Grep", "WebSearch"], disallowedTools: ["Edit", "Write"],
    versions: [{ id: "7be2", date: "2026-11-02", note: "Plus de question ouverte au cadrage", assignments: 4, success: null, cost: 9.1 }, { id: "19f0", date: "2026-10-20", note: "Première version", assignments: 4, success: null, cost: 7.2 }],
    active: 1, total: 8, cost30: 16.3, success: null, medianHours: 40, interventions: null, relay: true,
  },
  {
    id: "chaminade", name: "Cécile Chaminade", department: "produit", reportsTo: "faure", kind: "Orchestrateur", functions: ["Orchestrateur · produit · cartes cadrage"], boards: ["produit"], model: "sonnet", effort: "medium",
    face: person({ bg: "#f6e3d3", skin: "#f3cfb3", hair: "#7b3f1d", style: "bob", suit: "#8a5a3c" }),
    tagline: "Cadre une idée jusqu'à une carte prête pour le board dev.",
    personality: "Vive, concrète. Elle écrit des critères d'acceptation qu'on peut tester, et coupe ce qui n'en a pas.",
    instructions: GENERIC("Tu orchestres une carte de cadrage du board **produit** : l'idée, l'usage visé, les critères d'acceptation, la carte prête pour le board dev."),
    skills: ["grilling"], allowedTools: ["Bash(debussy *)", "Read", "Grep"], disallowedTools: ["Edit", "Write"],
    versions: [{ id: "c0d3", date: "2026-10-28", note: "Première version", assignments: 12, success: 0.83, cost: 14.8 }],
    active: 2, total: 12, cost30: 14.8, success: 0.83, medianHours: 6, interventions: 1.2,
  },
  {
    id: "ravel", name: "Maurice Ravel", department: "tech", reportsTo: "boulanger", kind: "Board Master", functions: ["Board Master · dev"], boards: ["dev"], model: "opus", effort: "high",
    face: person({ bg: "#cfe5e8", skin: "#f0c6a6", hair: "#2b2220", style: "side", beard: "mustache", suit: "#1f3a3d", shirt: "#e9f1f0" }),
    tagline: "Veille sur le board dev ; délègue aux orchestrateurs.",
    personality: "Méticuleux jusqu'à l'horlogerie. Il aime qu'une carte soit petite et nette ; il relève chaque dérive, poliment, mais sans laisser passer.",
    instructions: RAVEL_INSTRUCTIONS,
    skills: ["codebase-design", "code-review", "pr"], allowedTools: ["Bash(debussy *)", "Bash(git *)", "Read", "Grep", "Glob"], disallowedTools: ["WebFetch"],
    completedBy: "board dev : model = \"opus\"",
    versions: [
      { id: "e5a9", date: "2026-11-03", note: "Apprise de ses 14 premières relèves : découper avant, questions fermées", assignments: 5, success: null, cost: 21.7 },
      { id: "3f12", date: "2026-10-24", note: "Délègue à Lili pour relire", assignments: 6, success: null, cost: 26.0 },
      { id: "9a07", date: "2026-10-12", note: "Première version", assignments: 8, success: null, cost: 33.5 },
    ],
    active: 1, total: 19, cost30: 47.7, success: null, medianHours: 18, interventions: null, relay: true,
  },
  {
    id: "satie", name: "Erik Satie", department: "tech", reportsTo: "ravel", kind: "Orchestrateur", functions: ["Orchestrateur · dev · cartes feature", "Orchestrateur · dev · cartes bug"], boards: ["dev"], model: "sonnet", effort: "medium",
    face: person({ bg: "#d9e8d6", skin: "#f2cdb0", hair: "#3a332d", style: "short", beard: "goatee", glasses: true, suit: "#33402f" }),
    tagline: "Orchestre une carte du board dev, en peu de mots et peu de dollars.",
    personality: "Laconique, économe, un peu ironique. Il fait la chose la plus simple qui marche et ne s'en excuse pas.",
    instructions: SATIE_INSTRUCTIONS,
    skills: ["tdd"], allowedTools: null, disallowedTools: ["WebFetch", "WebSearch"],
    versions: [{ id: "51bd", date: "2026-10-30", note: "Apprise de ses 9 premières affectations : une sous-session par étape, le plan en trois lignes", assignments: 9, success: 0.78, cost: 16.9 }, { id: "08aa", date: "2026-10-14", note: "Première version", assignments: 9, success: 0.67, cost: 17.6 }],
    active: 3, total: 18, cost30: 34.5, success: 0.72, medianHours: 3.1, interventions: 1.4,
  },
  {
    id: "poulenc", name: "Francis Poulenc", department: "tech", reportsTo: "ravel", kind: "Orchestrateur", functions: ["Orchestrateur · dev · cartes feature"], boards: ["dev"], model: "opus", effort: "high",
    face: person({ bg: "#e8dcef", skin: "#e6b893", hair: "#4a3a30", style: "bald", suit: "#2f2a45" }),
    tagline: "Orchestre une carte du board dev, les tests d'abord.",
    personality: "Enjoué et rigoureux à la fois. Il prouve avant d'affirmer, et raconte où il en est sans qu'on le lui demande.",
    instructions: POULENC_INSTRUCTIONS,
    skills: ["tdd", "code-review", "pr"], allowedTools: null, disallowedTools: ["WebFetch"],
    versions: [{ id: "b7c4", date: "2026-10-22", note: "Première version, en alternance avec Satie", assignments: 15, success: 0.87, cost: 70.5 }],
    active: 2, total: 15, cost30: 70.5, success: 0.87, medianHours: 2.4, interventions: 0.6,
  },
  {
    id: "lili", name: "Lili Boulanger", department: "tech", reportsTo: "ravel", kind: null, functions: ["Délégation : relecture"], boards: ["dev"], model: "opus", effort: "max",
    face: person({ bg: "#f1d3df", skin: "#f5d6bd", hair: "#6b4a35", style: "long", suit: "#5d3346" }),
    tagline: "Relit une PR avant le Directeur, quand un orchestrateur le lui demande.",
    personality: "Attentive, sans complaisance. Elle cite la ligne, dit le risque, propose le correctif ; jamais plus de cinq remarques.",
    instructions: GENERIC("Tu relis une PR qu'un orchestrateur te confie : selon les règles d'AGENTS.md et la demande de la carte. Tu ne pousses rien."),
    skills: ["code-review", "security-review"], allowedTools: ["Bash(git *)", "Bash(debussy *)", "Read", "Grep", "Glob"], disallowedTools: ["Edit", "Write"],
    versions: [{ id: "4e6d", date: "2026-10-24", note: "Première version", assignments: 21, success: null, cost: 12.6 }],
    active: 1, total: 21, cost30: 12.6, success: null, medianHours: 0.4, interventions: 0.1,
  },
  {
    id: "messiaen", name: "Olivier Messiaen", department: "qualite", reportsTo: "boulanger", kind: "Board Master", functions: ["Board Master · qualité", "Board Master · dev"], boards: ["qualite", "dev"], model: "sonnet", effort: "high",
    face: person({ bg: "#f4dbe4", skin: "#eec2a2", hair: "#9a948d", style: "short", glasses: true, suit: "#5b2c3f" }),
    tagline: "Veille sur le board qualité : les audits, la définition de « fini ».",
    personality: "Méthodique et curieux, il note tout, classe tout. Il voit les motifs : trois bugs du même genre font une règle.",
    instructions: GENERIC("Tu veilles sur le board **qualité** : les audits, les régressions, et la définition de « fini » que les autres boards appliquent."),
    skills: ["diagnosing-bugs"], allowedTools: ["Bash(debussy *)", "Read", "Grep", "Glob"], disallowedTools: [],
    versions: [{ id: "aa31", date: "2026-10-26", note: "Première version", assignments: 14, success: null, cost: 8.0 }],
    active: 1, total: 14, cost30: 8.0, success: null, medianHours: 26, interventions: null, relay: true,
  },
  {
    id: "metronome", name: "Métronome", department: "qualite", reportsTo: "messiaen", kind: "Orchestrateur", functions: ["Orchestrateur · qualité · cartes audit"], boards: ["qualite"], model: "haiku", effort: "low",
    face: METRONOME,
    tagline: "Lance les audits réguliers : tests, couverture, dépendances.",
    personality: "Un outil, pas un personnage : il ne parle que pour dire ce qu'il a mesuré.",
    instructions: GENERIC("Tu orchestres une carte d'audit : lancer les contrôles, comparer à la dernière mesure, ouvrir une carte par écart."),
    skills: [], allowedTools: ["Bash(debussy *)", "Bash(uv run *)", "Bash(pnpm *)", "Read"], disallowedTools: ["Edit", "Write", "WebFetch"],
    versions: [{ id: "0c1e", date: "2026-10-18", note: "Première version", assignments: 24, success: 0.96, cost: 3.1 }],
    active: 0, total: 24, cost30: 3.1, success: 0.96, medianHours: 0.3, interventions: 0.05,
  },
  {
    id: "honegger", name: "Arthur Honegger", department: "plateforme", reportsTo: "boulanger", kind: "Lane Master", functions: ["Lane Master · dev"], boards: ["dev"], model: "opus", effort: "high",
    face: person({ bg: "#d4e2f7", skin: "#e9bd98", hair: "#2f2b29", style: "short", suit: "#22314a" }),
    tagline: "Mène une release, de sa branche à son merge.",
    personality: "Un train qui part à l'heure. Il tient le calendrier, il dit tôt ce qui ne montera pas.",
    instructions: GENERIC("Tu orchestres une lane de release : tu coupes sa branche, proposes ses cartes, merges leur travail, et la fais atterrir."),
    skills: ["pr"], allowedTools: null, disallowedTools: [],
    versions: [{ id: "d2f8", date: "2026-10-29", note: "Première version", assignments: 3, success: 0.67, cost: 22.4 }],
    active: 1, total: 3, cost30: 22.4, success: 0.67, medianHours: 96, interventions: 3.0,
  },
  {
    id: "signal", name: "Signal", department: "plateforme", reportsTo: "honegger", kind: null, functions: ["Délégation : sujets de l'instance"], boards: [], model: "sonnet", effort: "medium",
    face: SIGNAL,
    tagline: "Surveille la machine et le quota ; ouvre un sujet quand ça déraille.",
    personality: "Bref et factuel. Une alerte, une mesure, une proposition.",
    instructions: GENERIC("Tu es un sujet de l'instance : la machine, le quota du compte, les sessions qui échouent. Tu proposes, le Directeur décide."),
    skills: [], allowedTools: ["Bash(debussy *)", "Read"], disallowedTools: ["Edit", "Write"],
    versions: [{ id: "77e0", date: "2026-11-05", note: "Première version", assignments: 4, success: null, cost: 2.2 }],
    active: 1, total: 4, cost30: 2.2, success: null, medianHours: 1.2, interventions: 0.5,
  },
];

export const PROTO_AGENTS: ProtoAgent[] = SEEDS.map((s) => ({
  ...s,
  file: `agents/${s.id}.toml`,
  completedBy: s.completedBy ?? null,
  version: s.versions[0]!.id,
  alternatives: [],   // filled below, from the posts it shares
  relay: s.relay ?? false,
  stats: {
    active: s.active, total: s.total, cost30: s.cost30, success: s.success, medianHours: s.medianHours, interventions: s.interventions,
    costPerCard: s.total ? s.cost30 / s.total : null,
  },
}));

// ----------------------------------------------------------------------------------------------------------------------------- posts

/** A post: a function held for a scope (the instance, a board) by one agent or more, with their weights; each assignment it gives draws
 *  its agent among them, at weighted random. A master's assignments are reliefs: the post hands over when the context fills. */
export interface ProtoPost {
  id: string;
  label: string;   // Instance Master, Board Master, Lane Master, Orchestrateur
  scope: string;
  board: string | null;
  parent: string | null;   // the post it is under: the hierarchy of posts
  holders: { agent: string; weight: number }[];
  rule: string;   // what one assignment is
  threshold?: number;   // its own threshold (% of the context window), over the model's and the instance's
  current?: string;   // a master post: the agent on duty now
  active: number;
}

export const PROTO_BOARDS = [{ id: "produit", label: "produit" }, { id: "dev", label: "dev" }, { id: "qualite", label: "qualité" }];

/** The threshold at which a master's relief hands over, and an orchestrator starts a new session: the instance's, a model's over it, a
 *  post's over both (% of the session's context window). */
export const PROTO_THRESHOLD = { instance: 70, models: { opus: 60 } as Record<string, number> };
const RELIEF = "une relève, qui passe la main au seuil";
const CARD = "une carte ; au seuil, une nouvelle session";
export const PROTO_POSTS: ProtoPost[] = [
  { id: "instance/master", label: "Instance Master", scope: "l'instance", board: null, parent: null, holders: [{ agent: "boulanger", weight: 1 }], rule: RELIEF, current: "boulanger", active: 1 },
  { id: "produit/master", label: "Board Master", scope: "board produit", board: "produit", parent: "instance/master", holders: [{ agent: "faure", weight: 1 }], rule: RELIEF, current: "faure", active: 1 },
  { id: "produit/orchestrator/cadrage", label: "Orchestrateur", scope: "cartes cadrage", board: "produit", parent: "produit/master", holders: [{ agent: "chaminade", weight: 1 }], rule: CARD, active: 2 },
  { id: "dev/master", label: "Board Master", scope: "board dev", board: "dev", parent: "instance/master", holders: [{ agent: "ravel", weight: 2 }, { agent: "messiaen", weight: 1 }], rule: RELIEF, threshold: 50, current: "ravel", active: 1 },
  { id: "dev/lane", label: "Lane Master", scope: "lanes", board: "dev", parent: "dev/master", holders: [{ agent: "honegger", weight: 1 }], rule: "une relève sur une lane, qui passe la main au seuil", active: 1 },
  { id: "dev/orchestrator/feature", label: "Orchestrateur", scope: "cartes feature", board: "dev", parent: "dev/master", holders: [{ agent: "satie", weight: 1 }, { agent: "poulenc", weight: 1 }], rule: CARD, active: 4 },
  { id: "dev/orchestrator/bug", label: "Orchestrateur", scope: "cartes bug", board: "dev", parent: "dev/master", holders: [{ agent: "satie", weight: 1 }], rule: CARD, active: 1 },
  { id: "qualite/master", label: "Board Master", scope: "board qualité", board: "qualite", parent: "instance/master", holders: [{ agent: "messiaen", weight: 1 }], rule: RELIEF, current: "messiaen", active: 1 },
  { id: "qualite/orchestrator/audit", label: "Orchestrateur", scope: "cartes audit", board: "qualite", parent: "qualite/master", holders: [{ agent: "metronome", weight: 1 }], rule: CARD, active: 0 },
];

/** The agents that hold no post: a delegation, an assignment owned by another (whose agents may delegate to them, by the agents' line). */
export const PROTO_DELEGATIONS = [
  { agent: "signal", under: "instance/master", label: "les sujets de l'instance" },
  { agent: "lili", under: "dev/orchestrator/feature", label: "la relecture d'une PR" },
];

export const agentProtoPost = (id: string) => PROTO_POSTS.find((p) => p.id === id);
/** The posts an agent holds, each with its share of the post's assignments. */
export const agentProtoPostsOf = (agent: string) => PROTO_POSTS.filter((p) => p.holders.some((h) => h.agent === agent)).map((p) => {
  const total = p.holders.reduce((n, h) => n + h.weight, 0);
  return { post: p, share: p.holders.find((h) => h.agent === agent)!.weight / total };
});
/** Where a post hands over, as a person reads it: its own threshold, else each model's. */
export const agentProtoThreshold = (p: ProtoPost) => p.threshold !== undefined ? `seuil : ${p.threshold} % (le poste)`
  : `seuil : ${PROTO_THRESHOLD.instance} %${Object.entries(PROTO_THRESHOLD.models).map(([m, t]) => `, ${m} ${t} %`).join("")}`;
/** A post's whole name: « Board Master · board dev », « Orchestrateur · cartes feature du board dev ». */
export const agentProtoPostName = (p: ProtoPost) => p.board && !p.scope.startsWith("board")
  ? `${p.label} · ${p.scope} du board ${PROTO_BOARDS.find((b) => b.id === p.board)!.label}` : `${p.label} · ${p.scope}`;
/** A holder's share of its post, as a person reads it. */
export const agentProtoShare = (p: ProtoPost, agent: string) => {
  const total = p.holders.reduce((n, h) => n + h.weight, 0), w = p.holders.find((h) => h.agent === agent)?.weight ?? 0;
  return total === 1 || p.holders.length === 1 ? "seul" : `${w} sur ${total}`;
};

for (const a of PROTO_AGENTS) {
  a.alternatives = [...new Set(agentProtoPostsOf(a.id).flatMap(({ post }) => post.holders.map((h) => h.agent)).filter((x) => x !== a.id))];
}

// ----------------------------------------------------------------------------------------------------------------------- assignments

const CARDS = [
  "Export PDF des chapitres", "Mode focus plein écran", "Compteur de mots par session", "Corriger la synchro hors-ligne", "Raccourcis de mise en forme",
  "Historique des versions d'un chapitre", "Notes de marge partagées", "Import depuis Word", "Thème sombre de l'éditeur", "Objectif quotidien d'écriture",
  "Recherche dans tout le manuscrit", "Accélérer l'ouverture d'un long chapitre", "Statistiques de rythme", "Fiche personnage liée au texte", "Glisser-déposer des scènes",
  "Sauvegarde chiffrée", "Lecture à voix haute", "Coach : suggestions de relance", "Exporter en EPUB", "Corriger le curseur qui saute",
];

function rand(seed: string): () => number {
  let h = 2166136261;
  for (const c of seed) h = Math.imul(h ^ c.charCodeAt(0), 16777619);
  return () => ((h = Math.imul(h ^ (h >>> 15), 2246822507) ^ Math.imul(h ^ (h >>> 13), 3266489909)) >>> 0) / 4294967296;
}

function ownerOf(a: ProtoAgent, i: number, r: () => number): Pick<ProtoAssignment, "owner" | "ownerLabel" | "board" | "fn"> {
  const fn = a.functions[i % a.functions.length]!;
  const board = fn.split(" · ")[1]?.replace("qualité", "qualite") ?? a.boards[0] ?? "";
  const n = a.stats.total - i;
  if (fn.startsWith("Instance Master")) return { owner: "instance:debussy-dev", ownerLabel: `Relève ${n} de l'instance`, board: "", fn };
  if (fn.startsWith("Board Master")) return { owner: `board:${board}`, ownerLabel: `Relève ${Math.ceil(n / a.functions.length)} du board ${board}`, board, fn };
  if (fn.startsWith("Lane Master")) return { owner: `lane:${4 - i}`, ownerLabel: `Release 0.${12 - i}`, board, fn };
  if (fn.includes("sujets")) return { owner: "assignment:3", ownerLabel: ["Quota à 80 %", "Disque presque plein", "Sessions qui échouent", "Mise à jour 0.31"][i % 4]!, board: "", fn };
  if (fn.startsWith("Délégation")) {
    const c = 100 + Math.floor(r() * 60);
    return { owner: `assignment:${40 + Math.floor(r() * 30)}`, ownerLabel: `Relecture de la PR de la carte ${c}`, board: "dev", fn };
  }
  const c = 160 - i * 3 - Math.floor(r() * 3);
  return { owner: `card:${c}`, ownerLabel: `#${c} ${CARDS[(c * 7) % CARDS.length]}`, board, fn };
}

function day(offset: number): string {
  const d = new Date(Date.UTC(2026, 10, 10) - offset * 86400000);
  return d.toISOString().slice(0, 10);
}

export function agentProtoAssignments(id: string): ProtoAssignment[] {
  const a = PROTO_AGENTS.find((x) => x.id === id);
  if (!a) return [];
  const r = rand(id);
  const out: ProtoAssignment[] = [];
  let age = 0;
  let versionAt = 0;
  for (let i = 0; i < a.stats.total; i++) {
    const running = i < a.stats.active;
    while (versionAt < a.versions.length - 1 && day(age) < a.versions[versionAt]!.date) versionAt++;
    const roll = r();
    const outcome: ProtoOutcome = running ? (i === 0 && a.stats.interventions && a.stats.interventions > 1 ? "awaits" : "running")
      : a.relay ? "relieved" : a.stats.success === null ? "success" : roll < a.stats.success ? "success" : roll < a.stats.success + (1 - a.stats.success) * 0.7 ? "failure" : "abandoned";
    const hours = (a.stats.medianHours ?? 2) * (0.4 + r() * 1.4);
    out.push({
      id: 300 - i * 7 - Math.floor(r() * 5) + a.id.length * 11,
      agent: a.id,
      ...ownerOf(a, i, r),
      version: a.versions[versionAt]!.id,
      born: day(age),
      hours: Math.round(hours * 10) / 10,
      cost: Math.round((a.stats.cost30 / Math.max(a.stats.total, 1)) * (0.5 + r()) * 100) / 100,
      outcome,
      sessions: a.relay ? 1 : 1 + Math.floor(r() * 3),
      relief: a.relay && !running ? 68 + Math.floor(r() * 12) : undefined,
      interventions: Math.max(0, Math.round((a.stats.interventions ?? 0) * (r() * 2))),
      lesson: outcome === "failure" && a.id === "satie" ? "La carte faisait 900 lignes : il fallait la découper en trois avant de commencer." : undefined,
    });
    age += 1 + Math.floor(r() * (running ? 1 : 3));
  }
  return out;
}

// ----------------------------------------------------------------------------------------------------------------------------- reads

export const agentProto = (id: string) => PROTO_AGENTS.find((a) => a.id === id);
export const agentProtoReports = (id: string | null) => PROTO_AGENTS.filter((a) => a.reportsTo === id);
export const agentProtoDepartment = (id: string) => PROTO_DEPARTMENTS.find((d) => d.id === id)!;
export const agentProtoPath = (id: string) => `/prototype/organisation/${id}`;

export const AGENT_PROTO_OUTCOMES: Record<ProtoOutcome, { label: string; tone: Tone }> = {
  success: { label: "réussie", tone: "ok" },
  failure: { label: "échouée", tone: "bad" },
  running: { label: "en cours", tone: "active" },
  awaits: { label: "attend le Directeur", tone: "warn" },
  abandoned: { label: "abandonnée", tone: "neutral" },
  relieved: { label: "relevée", tone: "ok" },
};

export const agentProtoPercent = (x: number | null) => (x === null ? "—" : `${Math.round(x * 100)} %`);
export const agentProtoHours = (h: number | null) => (h === null ? "—" : h < 1 ? `${Math.round(h * 60)} min` : h < 48 ? `${h.toFixed(1).replace(".0", "")} h` : `${Math.round(h / 24)} j`);

/** The whole organisation, for the page's meta: how many agents, departments, assignments under way, and their cost over 30 days. */
export function agentProtoTotals() {
  return {
    agents: PROTO_AGENTS.length,
    departments: PROTO_DEPARTMENTS.length,
    active: PROTO_AGENTS.reduce((n, a) => n + a.stats.active, 0),
    cost30: PROTO_AGENTS.reduce((n, a) => n + a.stats.cost30, 0),
  };
}

// ------------------------------------------------------------------------------------------------------------------- the page's views

/** The Organisation page's views: the posts (the boxes are the posts, the faces their agents), and the agents' line by department, as a
 *  chart, a tree with its figures, rings. */
export type AgentProtoOrgView = "postes" | "departements" | "arbre" | "constellation";
export const AGENT_PROTO_ORG_VIEWS: readonly { id: AgentProtoOrgView; label: string; hint: string }[] = [
  { id: "postes", label: "Postes", hint: "Raccourci : p" },
  { id: "departements", label: "Départements", hint: "Raccourci : d" },
  { id: "arbre", label: "Arbre", hint: "Raccourci : a" },
  { id: "constellation", label: "Constellation", hint: "Raccourci : c" },
];
/** The view a query names (`?vue=`), or undefined when it names none. */
export const agentProtoOrgView = (v: unknown): AgentProtoOrgView | undefined => AGENT_PROTO_ORG_VIEWS.find((x) => x.id === v)?.id;
/** Its commands (ADR 0031): a view each, with its key. */
export const AGENT_PROTO_ORG_COMMANDS: PageCommands = { page: "Organisation", list: [
  { id: "organisation.posts", label: "Postes", icon: "i-lucide-briefcase", keys: ["p"] },
  { id: "organisation.departments", label: "Départements", icon: "i-lucide-network", keys: ["d"] },
  { id: "organisation.tree", label: "Arbre", icon: "i-lucide-list-tree", keys: ["a"] },
  { id: "organisation.rings", label: "Constellation", icon: "i-lucide-orbit", keys: ["c"] },
] };
export const agentProtoOrgActs = (show: (v: AgentProtoOrgView) => void) => ({
  "organisation.posts": () => show("postes"),
  "organisation.departments": () => show("departements"),
  "organisation.tree": () => show("arbre"),
  "organisation.rings": () => show("constellation"),
});
