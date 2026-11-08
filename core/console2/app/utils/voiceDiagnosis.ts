// Le premier message d'une conversation de diagnostic de la voix (Réglages › Extensions › « Diagnostiquer avec un agent ») : ce que la page
// sait (l'état de `bin/voice status`, la sortie de l'installation) et ce qu'on attend de l'agent. Pur, testé.
import type { VoiceExtView } from "../../contract-guildery/extensions.ts";
import { MAIL_TEXT_MAX } from "../../contract-guildery/releases.ts";

const SETUP = { idle: "jamais lancée", running: "en cours", done: "terminée", failed: "en échec" } as const;
export const SETUP_LOG = "runtime/logs/voice-setup.log";   // où la passerelle garde la sortie de `bin/voice setup`
// Qui lit : AIOps (`ops`) s'il y en a un (il tient la console et le tableau d'auto-amélioration) ; sinon le Maestro (`governor`), seul agent de
// certaines instances. Un agent de département lit et conseille : il n'installe rien et n'écrit pas de code (core/prompts/department.md),
// il cadre une carte ou donne les commandes. Le Maestro, lui, lance des sessions (`bin/debussy session tell`) : il peut faire corriger.
export type Agent = "ops" | "governor";
export const diagnosisAgent = (recipients: readonly { id: string }[]): Agent | undefined =>
  recipients.some((r) => r.id === "ops") ? "ops" : recipients.some((r) => r.id === "governor") ? "governor" : undefined;

const CAUSE = [
  "1. Trouve la cause à partir des sources : `bin/voice` (setup, status), `docs/operating/runtime.md` (§ The Voix extension), le journal ci-dessus, `uname -a`, `nvidia-smi`.",
  "2. Dis-moi si cela vient de la machine (GPU, uv, paquets, plateforme) ou du code de `bin/voice`.",
];
const FIX: Record<Agent, string[]> = {
  ops: [
    "3. Rien à installer toi-même. Si c'est du code : cadre-le en carte d'auto-amélioration, que je tranche d'un Go. Si c'est la machine : donne-moi les commandes exactes à lancer, ou une ask.",
    "4. Dis-moi quoi vérifier ensuite : je relance l'installation depuis la page.",
  ],
  governor: [
    "3. Si c'est du code de `bin/voice` : fais-le corriger par une session (worktree, puis `bin/land`). Si c'est la machine : donne-moi les commandes exactes, ou une ask ; ne lance aucun téléchargement lourd (plusieurs Go) sans mon accord.",
    "4. Dis-moi quoi vérifier ensuite : je relance l'installation depuis la page.",
  ],
};

export function voiceDiagnosis(v: VoiceExtView, agent: Agent = "ops"): string {
  const ASK = ["Ce que j'attends de toi :", ...CAUSE, ...FIX[agent]].join("\n");
  const mark = (ok: boolean) => (ok ? "installée" : "non installée");
  const head = [
    "Diagnostic de l'extension Voix (dictée Whisper, lecture Piper), lancé depuis Réglages › Extensions.",
    "",
    "Constat :",
    `- Dictée : ${mark(v.dictation)} · Lecture à voix haute : ${mark(v.reading)}`,
    `- GPU : ${v.gpu || "libre"}`,
    `- Dossier d'installation : ${v.dir || "VOICE_DIR de bin/voice"}`,
    `- Installation : ${SETUP[v.setup.state]}`,
    ...(v.error ? [`- bin/voice ne répond pas : ${v.error}`] : []),
  ];
  const tail = v.setup.tail.length ? ["", `Dernières lignes de sa sortie (journal complet : ${SETUP_LOG}) :`, "```", "@@TAIL@@", "```"] : [];
  const rest = ["", ASK];
  // La sortie d'un échec peut être longue : c'est elle qu'on rogne (par le début), jamais ce qu'on demande.
  const fixed = [...head, ...tail, ...rest].join("\n").replace("@@TAIL@@", "").length;
  let lines = v.setup.tail.map((l) => l.trimEnd());
  let body = lines.join("\n");
  const room = Math.max(0, MAIL_TEXT_MAX - fixed);
  if (body.length > room) { body = body.slice(body.length - room); lines = [body.slice(body.indexOf("\n") + 1)]; body = lines.join("\n"); }
  return [...head, ...tail, ...rest].join("\n").replace("@@TAIL@@", body);
}
