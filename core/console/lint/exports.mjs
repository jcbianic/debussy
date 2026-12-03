// A name the console's utils and composables export has a user: another file of the console, or of an extension's console layer, which draws
// on the console's API (`useActiveField` is the probe's). Tests do not count. Held by lint/exports.test.mjs, not by a rule of one file: it reads
// them all. Interface: `deadExports`, `consoleSources`, `uncommented`, `UNUSED`.
import { globSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import ts from "typescript";
import { ROOT } from "./debussy.mjs";

/** The files whose exports are held: the shell's, and each layer's utils and composables. */
const HELD = /^(app\/.+\.ts|layers\/[^/]+\/app\/(utils|composables)\/.+\.ts)$/;
const TEST = /\.test\.(ts|mjs)$/;

/** The exports that have no user yet, found when the rule was written, each with why it is here (only tests name it, or no file does): a debt, which only shrinks.
 * Take a name out when it gains a user or loses its `export`; add none: a new export has a user. */
export const UNUSED = {
  "app/composables/useRead.ts": { "sameInRequest": "only tests name it" },
  "app/composables/useShell.ts": { "sidebarFolded": "only tests name it", "sidebarToggle": "only tests name it" },
  "app/utils/appearance.ts": { "DEFAULT_PALETTE": "only tests name it", "DEFAULT_STYLE": "only tests name it", "FONTS": "only tests name it", "isPalette": "only tests name it", "legacySkin": "only tests name it" },
  "app/utils/fields.ts": { "NO_EXTENSION": "only tests name it", "textField": "only tests name it" },
  "app/utils/journal.ts": { "journalEpisodes": "only tests name it" },
  "app/utils/keys.ts": { "goId": "only tests name it (a comment of nav.ts said the word)", "CONSOLE_COMMANDS": "only tests name it", "PALETTE_GROUPS": "only tests name it", "shortcutKey": "only tests name it", "whileTyping": "only tests name it" },
  "app/utils/libraryFilter.ts": { "libraryFrom": "only tests name it" },
  "app/utils/locale.ts": { "DEFAULT_LANGUAGE": "only tests name it", "pluralRules": "only tests name it" },
  "app/utils/markdown.ts": { "parseInline": "only tests name it" },
  "app/utils/nav.ts": { "HOME_NAV": "only tests name it" },
  "app/utils/page.ts": { "PAGE_SIZE": "only tests name it" },
  "app/utils/persona.ts": { "providerVoice": "only tests name it" },
  "app/utils/polling.ts": { "LEDGER_QUIET_MS": "only tests name it", "ledgerFeed": "only tests name it" },
  "app/utils/provider.ts": { "CLAUDE": "only tests name it" },
  "app/utils/reachable.ts": { "CURTAIN_DELAY_MS": "only tests name it", "DOWN_AFTER": "only tests name it", "FAILED_AFTER_MS": "only tests name it", "MIN_SHOWN_MS": "only tests name it", "reachCanLeave": "only tests name it" },
  "app/utils/reword.ts": { "COMPOSER_SURFACES": "only tests name it" },
  "app/utils/role.ts": { "ROLE_HUES": "only tests name it" },
  "app/utils/tile.ts": { "TILE_FACES": "only tests name it" },
  "app/utils/tone.ts": { "TONES": "only tests name it" },
  "layers/agent/app/utils/agentDelegations.ts": { "FOLD_OVER": "only tests name it" },
  "layers/agent/app/utils/agentSkills.ts": { "skillsFiltered": "only tests name it" },
  "layers/agent/app/utils/assignments.ts": { "COST_WINDOWS": "only tests name it", "LEARNING_AMONG": "only tests name it" },
  "layers/board/app/utils/boardAddress.ts": { "BOARD_TABS": "only tests name it" },
  "layers/board/app/utils/boardDelivered.ts": { "DELIVERED_TINTS": "only tests name it", "passes": "only tests name it (a comment of boardNetwork.ts said the word)" },
  "layers/board/app/utils/boardDrain.ts": { "boardDrainText": "only tests name it" },
  "layers/board/app/utils/boardFlowIcons.ts": { "FLOW_ICONS": "only tests name it" },
  "layers/board/app/utils/boardNav.ts": { "boardNavItems": "only tests name it", "boardPipeline": "only tests name it", "BOARDS_NAV": "only tests name it" },
  "layers/board/app/utils/boardRoutines.ts": { "BOARD_ROUTINE_HELD": "only tests name it" },
  "layers/board/app/utils/boards.ts": { "boardDefaultRepository": "only tests name it", "boardSources": "only tests name it" },
  "layers/board/app/utils/boardSettings.ts": { "boardProblemFamily": "only tests name it" },
  "layers/board/app/utils/boardStewards.ts": { "BOARD_RELIEFS_SHOWN": "only tests name it", "BOARD_STEWARD_STATUS": "only tests name it", "boardStageKey": "only tests name it" },
  "layers/board/app/utils/boardTeam.ts": { "BOARD_PEEK_CARDS": "only tests name it", "BOARD_PILLS": "only tests name it", "BOARD_PRESENCE": "only tests name it", "boardRecruitState": "only tests name it" },
  "layers/board/app/utils/boardWorkflow.ts": { "entryWords": "only tests name it", "flowKey": "only tests name it" },
  "layers/card/app/composables/useCardDiffReading.ts": { "CARD_DIFF_BY_STORE": "only tests name it" },
  "layers/card/app/utils/cardCaptures.ts": { "cardProofsPaired": "only tests name it" },
  "layers/card/app/utils/cardClone.ts": { "STALE_FETCH_MS": "only tests name it" },
  "layers/card/app/utils/cardCloneLayout.ts": { "commitsOf": "only tests name it", "DOTS": "only tests name it" },
  "layers/card/app/utils/cardCommands.ts": { "CARD_QUESTION_CONTEXT": "only tests name it" },
  "layers/card/app/utils/cardFeedback.ts": { "cardZoneValid": "only tests name it" },
  "layers/card/app/utils/cardMove.ts": { "cardRouteNumber": "only tests name it" },
  "layers/card/app/utils/cardRail.ts": { "cardPulls": "only tests name it" },
  "layers/card/app/utils/cardRelations.ts": { "cardMissionsRunning": "only tests name it", "cardPartyCost": "only tests name it", "cardRelationsAround": "only tests name it", "cardStewardPost": "only tests name it" },
  "layers/card/app/utils/cards.ts": { "cardTabLabel": "only tests name it" },
  "layers/card/app/utils/dag.ts": { "cardDagAsks": "only tests name it", "cardDagMissing": "only tests name it" },
  "layers/host/app/utils/host.ts": { "HOST_KEYS": "only tests name it" },
  "layers/instance/app/utils/instance.ts": { "stewardWork": "only tests name it", "updateLag": "only tests name it" },
  "layers/instance/app/utils/palettes.ts": { "SWATCH_TOKENS": "only tests name it" },
  "layers/plan/app/utils/planAddress.ts": { "planTabQuery": "only tests name it" },
  "layers/queue/app/utils/queue.ts": { "queueBusy": "only tests name it", "queueStateWords": "only tests name it" },
  "layers/session/app/utils/chat.ts": { "TICKS_AFTER": "only tests name it", "toolSummary": "only tests name it" },
  "layers/session/app/utils/sessions.ts": { "DEFAULT_SIZE": "only tests name it", "ENDED": "only tests name it", "ONGOING": "only tests name it", "SORT_KEYS": "only tests name it", "STATUS_FILTERS": "only tests name it" },
  "layers/session/app/utils/sessionTree.ts": { "countsText": "only tests name it", "GEOMETRY": "only tests name it", "messageId": "only tests name it", "pairCounts": "only tests name it", "pairItems": "only tests name it", "partiesOf": "only tests name it", "treeHues": "only tests name it", "waitText": "only tests name it" },
};

/** The values a file exports (a type or an interface is no value), by name. */
function exported(file, code) {
  const names = [];
  const source = ts.createSourceFile(file, code, ts.ScriptTarget.Latest, false);
  const has = (node) => ts.getModifiers(node)?.some((m) => m.kind === ts.SyntaxKind.ExportKeyword);
  for (const node of source.statements) {
    if (ts.isVariableStatement(node) && has(node)) names.push(...node.declarationList.declarations.map((d) => d.name.getText(source)));
    else if ((ts.isFunctionDeclaration(node) || ts.isClassDeclaration(node) || ts.isEnumDeclaration(node)) && has(node) && node.name) names.push(node.name.text);
    else if (ts.isExportDeclaration(node) && !node.isTypeOnly && !node.moduleSpecifier && node.exportClause && ts.isNamedExports(node.exportClause))
      names.push(...node.exportClause.elements.filter((e) => !e.isTypeOnly).map((e) => e.name.text));
  }
  return names;
}

/** A code without its comments (`/* *\/`, `<!-- -->`, and a `//` that starts a line or follows a space, never the one of a URL): a name said only in a comment has no user. */
export const uncommented = (code) => code.replace(/\/\*[\s\S]*?\*\//g, " ").replace(/<!--[\s\S]*?-->/g, " ").replace(/(^|\s)\/\/.*$/gm, "$1");

/** The exports held that no other file names, `[{ file, name }]` sorted. `sources` is `{ path (from the console's root): text }`, tests left out by the caller or by name. */
export function deadExports(sources) {
  const words = new Map(Object.entries(sources).filter(([f]) => !TEST.test(f)).map(([f, code]) => [f, new Set(uncommented(code).match(/[A-Za-z_$][\w$]*/g))]));
  const dead = [];
  for (const [file, code] of Object.entries(sources)) {
    if (!HELD.test(file) || TEST.test(file)) continue;
    for (const name of exported(file, code)) {
      if (![...words].some(([other, set]) => other !== file && set.has(name))) dead.push({ file, name });
    }
  }
  return dead.sort((a, b) => a.file.localeCompare(b.file) || a.name.localeCompare(b.name));
}

/** The console's sources and its extensions' console layers: `{ path from the console's root: text }`. */
export function consoleSources() {
  const globs = ["app/**/*.{ts,vue}", "layers/*/app/**/*.{ts,vue}", "server/**/*.ts", "*.ts", "e2e/probe/**/console/**/*.{ts,vue}", "../../extensions/*/debussy_*/console/**/*.{ts,vue}"];
  const files = globs.flatMap((g) => globSync(g, { cwd: ROOT, exclude: (name) => name === "node_modules" || name.startsWith(".") }));
  return Object.fromEntries(files.filter((f) => !TEST.test(f)).map((f) => [f, readFileSync(resolve(ROOT, f), "utf8")]));
}
