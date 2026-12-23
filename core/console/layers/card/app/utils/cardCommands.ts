// Without Vue or Nuxt: what the pages declare in their meta (ADR 0031), and the acts they give them.
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";
import { type CardArtifact, CARD_DIFF_TAB, CARD_JOURNAL_TAB, CARD_METRICS_TAB, CARD_TALK_TAB, CARD_TIMELINE_TAB, cardArtifactIsImage } from "./cards.ts";

export const CARD_QUESTION_CONTEXT = { id: "card.question.context", label: tk("card.commands.questionContext"), icon: "i-lucide-chevrons-up-down", keys: ["c"] } as const;

const CARD_DAG_BACK = { id: "card.dag.back", label: tk("card.commands.dagBack"), icon: "i-lucide-network", keys: ["escape"] } as const;
const CARD_DAG_NEXT = { id: "card.dag.next", label: tk("card.commands.dagNext"), icon: "i-lucide-arrow-right-to-line", keys: [] } as const;
const CARD_DAG_MOVES = [
  { id: "card.dag.need", label: tk("card.commands.dagNeed"), icon: "i-lucide-arrow-left", keys: ["arrowleft"] },
  { id: "card.dag.unblock", label: tk("card.commands.dagUnblock"), icon: "i-lucide-arrow-right", keys: ["arrowright"] },
  { id: "card.dag.prev", label: tk("card.commands.dagPrevious"), icon: "i-lucide-arrow-up", keys: ["arrowup"] },
  { id: "card.dag.after", label: tk("card.commands.dagAfter"), icon: "i-lucide-arrow-down", keys: ["arrowdown"] },
] as const;

/** With no selection, ⌫ is left to the browser. */
const CARD_TEXT_STRIKE = { id: "card.text.strike", label: tk("card.commands.textStrike"), icon: "i-lucide-strikethrough", keys: ["backspace"] } as const;

const CARD_FOCUS = { id: "card.focus", label: tk("card.commands.focus"), icon: "i-lucide-maximize", keys: ["f"] } as const;

/** Given an act only where the button can be used: by the captures region, on the card's tab and the artifact's page, and by the artifact's page for a prototype. */
const CARD_VIEWER_ZONE = { id: "card.viewer.zone", label: tk("card.commands.viewerZone"), icon: "i-lucide-square-dashed", keys: ["z"] } as const;

/** The card's own views, reached by their name from the palette: no key by default (ADR 0031), the instance gives one in its `[shortcuts]`. */
const CARD_VIEWS = [
  { id: "card.view.talk", tab: CARD_TALK_TAB, label: tk("card.tabs.talk"), icon: "i-lucide-messages-square" },
  { id: "card.view.diff", tab: CARD_DIFF_TAB, label: tk("card.tabs.diff"), icon: "i-lucide-file-diff" },
  { id: "card.view.journal", tab: CARD_JOURNAL_TAB, label: tk("card.tabs.journal"), icon: "i-lucide-scroll-text" },
  { id: "card.view.timeline", tab: CARD_TIMELINE_TAB, label: tk("card.tabs.timeline"), icon: "i-lucide-chart-gantt" },
  { id: "card.view.metrics", tab: CARD_METRICS_TAB, label: tk("card.tabs.metrics"), icon: "i-lucide-chart-column" },
] as const;

export const CARD_COMMANDS: PageCommands = { page: tk("card.one"), list: [
  ...CARD_VIEWS.map(({ id, label, icon }) => ({ id, label, icon, keys: [] })),
  { id: "card.artifacts", label: tk("card.commands.artifacts"), icon: "i-lucide-files", keys: [] },
  { id: "card.diff.next", label: tk("card.commands.diffNext"), icon: "i-lucide-chevron-down", keys: ["j"] },
  { id: "card.diff.previous", label: tk("card.commands.diffPrevious"), icon: "i-lucide-chevron-up", keys: ["k"] },
  { id: "card.diff.hunkNext", label: tk("card.commands.diffHunkNext"), icon: "i-lucide-chevrons-down", keys: ["shift+j"] },
  { id: "card.diff.hunkPrevious", label: tk("card.commands.diffHunkPrevious"), icon: "i-lucide-chevrons-up", keys: ["shift+k"] },
  { id: "card.diff.noteNext", label: tk("card.commands.diffNoteNext"), icon: "i-lucide-message-square-share", keys: ["m"] },
  { id: "card.diff.notePrevious", label: tk("card.commands.diffNotePrevious"), icon: "i-lucide-message-square-reply", keys: ["shift+m"] },
  { id: "card.diff.seen", label: tk("card.commands.diffSeen"), icon: "i-lucide-circle-check", keys: ["v"] },
  { id: "card.walkthrough.seen", label: tk("card.commands.walkthroughSeen"), icon: "i-lucide-circle-check", keys: ["v"] },
  { id: "card.walkthrough.previous", label: tk("card.commands.walkthroughPrevious"), icon: "i-lucide-arrow-left", keys: ["arrowleft"] },
  { id: "card.walkthrough.next", label: tk("card.commands.walkthroughNext"), icon: "i-lucide-arrow-right", keys: ["arrowright"] },
  CARD_FOCUS,
  { id: "card.decide", label: tk("card.commands.decide"), icon: "i-lucide-gavel", keys: ["d"] },
  { id: "card.course.previous", label: tk("card.commands.coursePrevious"), icon: "i-lucide-chevron-up", keys: ["["] },
  { id: "card.course.next", label: tk("card.commands.courseNext"), icon: "i-lucide-chevron-down", keys: ["]"] },
  { id: "card.column.previous", label: tk("card.commands.columnPrevious"), icon: "i-lucide-chevron-left", keys: ["{"] },
  { id: "card.column.next", label: tk("card.commands.columnNext"), icon: "i-lucide-chevron-right", keys: ["}"] },
  { id: "card.forYou.next", label: tk("card.forYou.next"), icon: "i-lucide-arrow-right-to-line", keys: ["n"] },
  { id: "card.split.parent", label: tk("card.commands.splitParent"), icon: "i-lucide-corner-left-up", keys: ["shift+u"] },
  { id: "card.pause", label: tk("card.commands.pause"), icon: "i-lucide-circle-pause", keys: ["shift+p"] },
  CARD_QUESTION_CONTEXT,
  CARD_TEXT_STRIKE,
  CARD_VIEWER_ZONE,
  CARD_DAG_BACK,
  CARD_DAG_NEXT,
  ...CARD_DAG_MOVES,
] };

/** On the card's page `f` is the focus (`card.focus`), the artifact's page being one click away. */
const CARD_VIEWER_FULL = { id: "card.viewer.full", label: tk("card.commands.viewerFull"), icon: "i-lucide-maximize", keys: ["f"] } as const;

export const CARD_ARTIFACT_COMMANDS: PageCommands = { page: tk("card.artifact"), list: [CARD_QUESTION_CONTEXT, CARD_DAG_BACK, CARD_DAG_NEXT, ...CARD_DAG_MOVES, CARD_TEXT_STRIKE, CARD_VIEWER_FULL, CARD_FOCUS, CARD_VIEWER_ZONE] };

export const cardArtifactViewed = (form: string, deposit?: Pick<CardArtifact, "name" | "pruned">) =>
  form === "captures" || (!["prototype", "questionnaire", "dag", "link"].includes(form) && !!deposit && !deposit.pruned && cardArtifactIsImage(deposit));

/** `open` shows a view; `artifacts` takes the keyboard to the list of the artifacts, given when the card has one. */
export const cardViewActs = (open?: (tab: string) => void, artifacts?: () => void) => ({ ...Object.fromEntries(CARD_VIEWS.map((v) => [v.id, open && (() => open(v.tab))])), "card.artifacts": artifacts });

/** Each given only where there is a card to go to (at an end, no act: the key does nothing and the palette does not show it). */
export const cardColumnActs = (column?: { previous?: () => void; next?: () => void }) => ({ "card.column.previous": column?.previous, "card.column.next": column?.next });

export const cardDiffActs = (diff?: { step?: (by: number) => void; seen?: () => void; hunk?: (by: 1 | -1) => void; note?: (by: 1 | -1) => void }) => ({
  "card.diff.next": diff?.step && (() => diff.step!(1)), "card.diff.previous": diff?.step && (() => diff.step!(-1)), "card.diff.hunkNext": diff?.hunk && (() => diff.hunk!(1)), "card.diff.hunkPrevious": diff?.hunk && (() => diff.hunk!(-1)), "card.diff.noteNext": diff?.note && (() => diff.note!(1)), "card.diff.notePrevious": diff?.note && (() => diff.note!(-1)), "card.diff.seen": diff?.seen,
});

/** `context` is given only when the current deposit has a wider context (without it, `c` is « Nouvelle carte »); `back` only with a box open (otherwise Échap is left to the page). The Diff's acts are the region's (`cardDiffActs`). */
export const cardActs = (focus?: () => void, pause?: () => void, context?: () => void, back?: () => void, next?: () => void, decide?: () => void, course?: (by: number) => void, forYou?: () => void, parent?: () => void) => ({
  "card.focus": focus, "card.pause": pause, "card.question.context": context, "card.dag.back": back, "card.dag.next": next, "card.decide": decide,
  "card.course.previous": course && (() => course(-1)), "card.course.next": course && (() => course(1)),
  "card.forYou.next": forYou, "card.split.parent": parent,
});
