// A name the console's utils and composables export has a user: another file of the console, or of an extension's console layer, which draws
// on the console's API (`useActiveField` is the probe's). Tests do not count. Held by lint/exports.test.mjs, not by a rule of one file: it reads
// them all. Interface: `deadExports`, `consoleSources`, `UNUSED`.
import { globSync, readFileSync } from "node:fs";
import { resolve } from "node:path";
import ts from "typescript";
import { ROOT } from "./debussy.mjs";

/** The files whose exports are held: the shell's, and each layer's utils and composables. */
const HELD = /^(app\/.+\.ts|layers\/[^/]+\/app\/(utils|composables)\/.+\.ts)$/;
const TEST = /\.test\.(ts|mjs)$/;

/** The exports that have no user yet, found when the rule was written (only tests, or no one, name them): a debt, which only shrinks. Take a name out
 * when it gains a user or loses its `export`; add none: a new export has a user. */
export const UNUSED = {
  "app/composables/useRead.ts": ["sameInRequest"],
  "app/composables/useShell.ts": ["sidebarFolded", "sidebarToggle"],
  "app/utils/appearance.ts": ["FONTS", "isPalette", "legacySkin"],
  "app/utils/fields.ts": ["NO_EXTENSION", "textField"],
  "app/utils/journal.ts": ["journalEpisodes"],
  "app/utils/keys.ts": ["CONSOLE_COMMANDS", "PALETTE_GROUPS", "shortcutKey", "whileTyping"],
  "app/utils/libraryFilter.ts": ["libraryFrom"],
  "app/utils/locale.ts": ["DEFAULT_LANGUAGE", "pluralRules"],
  "app/utils/markdown.ts": ["parseInline"],
  "app/utils/nav.ts": ["HOME_NAV"],
  "app/utils/page.ts": ["PAGE_SIZE"],
  "app/utils/persona.ts": ["providerVoice"],
  "app/utils/polling.ts": ["LEDGER_QUIET_MS", "ledgerFeed"],
  "app/utils/provider.ts": ["CLAUDE"],
  "app/utils/reachable.ts": ["CURTAIN_DELAY_MS", "DOWN_AFTER", "FAILED_AFTER_MS", "MIN_SHOWN_MS", "reachCanLeave"],
  "app/utils/reword.ts": ["COMPOSER_SURFACES"],
  "app/utils/role.ts": ["ROLE_HUES"],
  "app/utils/tile.ts": ["TILE_FACES"],
  "app/utils/tone.ts": ["TONES"],
  "layers/agent/app/utils/agentDelegations.ts": ["FOLD_OVER"],
  "layers/agent/app/utils/agentSkills.ts": ["skillsFiltered"],
  "layers/agent/app/utils/assignments.ts": ["COST_WINDOWS", "LEARNING_AMONG"],
  "layers/board/app/utils/boardAddress.ts": ["BOARD_TABS"],
  "layers/board/app/utils/boardDelivered.ts": ["DELIVERED_TINTS"],
  "layers/board/app/utils/boardDrain.ts": ["boardDrainText"],
  "layers/board/app/utils/boardFlowIcons.ts": ["FLOW_ICONS"],
  "layers/board/app/utils/boardNav.ts": ["boardNavItems", "boardPipeline", "BOARDS_NAV"],
  "layers/board/app/utils/boardRoutines.ts": ["BOARD_ROUTINE_HELD"],
  "layers/board/app/utils/boards.ts": ["boardDefaultRepository", "boardSources"],
  "layers/board/app/utils/boardSettings.ts": ["boardProblemFamily"],
  "layers/board/app/utils/boardStewards.ts": ["BOARD_RELIEFS_SHOWN", "BOARD_STEWARD_STATUS", "boardStageKey"],
  "layers/board/app/utils/boardTeam.ts": ["BOARD_PEEK_CARDS", "BOARD_PILLS", "BOARD_PRESENCE", "boardRecruitState"],
  "layers/board/app/utils/boardWorkflow.ts": ["entryWords", "flowKey"],
  "layers/card/app/composables/useCardDiffReading.ts": ["CARD_DIFF_BY_STORE"],
  "layers/card/app/utils/cardCaptures.ts": ["cardProofsPaired"],
  "layers/card/app/utils/cardClone.ts": ["STALE_FETCH_MS"],
  "layers/card/app/utils/cardCloneLayout.ts": ["commitsOf", "DOTS"],
  "layers/card/app/utils/cardCommands.ts": ["CARD_QUESTION_CONTEXT"],
  "layers/card/app/utils/cardFeedback.ts": ["cardZoneValid"],
  "layers/card/app/utils/cardMove.ts": ["cardRouteNumber"],
  "layers/card/app/utils/cardRail.ts": ["cardPulls"],
  "layers/card/app/utils/cardRelations.ts": ["cardMissionsRunning", "cardPartyCost", "cardRelationsAround", "cardStewardPost"],
  "layers/card/app/utils/cards.ts": ["cardTabLabel"],
  "layers/card/app/utils/dag.ts": ["cardDagAsks", "cardDagMissing"],
  "layers/host/app/utils/host.ts": ["HOST_KEYS"],
  "layers/instance/app/utils/instance.ts": ["stewardWork", "updateLag"],
  "layers/instance/app/utils/palettes.ts": ["SWATCH_TOKENS"],
  "layers/plan/app/utils/planAddress.ts": ["planTabQuery"],
  "layers/queue/app/utils/queue.ts": ["queueBusy", "queueStateWords"],
  "layers/session/app/utils/chat.ts": ["TICKS_AFTER", "toolSummary"],
  "layers/session/app/utils/sessions.ts": ["DEFAULT_SIZE", "ENDED", "ONGOING", "SORT_KEYS", "STATUS_FILTERS"],
  "layers/session/app/utils/sessionTree.ts": ["countsText", "GEOMETRY", "messageId", "pairCounts", "pairItems", "partiesOf", "treeHues", "waitText"],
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

/** The exports held that no other file names, `[{ file, name }]` sorted. `sources` is `{ path (from the console's root): text }`, tests left out by the caller or by name. */
export function deadExports(sources) {
  const words = new Map(Object.entries(sources).filter(([f]) => !TEST.test(f)).map(([f, code]) => [f, new Set(code.match(/[A-Za-z_$][\w$]*/g))]));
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
