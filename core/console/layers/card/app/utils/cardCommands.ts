// A card's commands (ADR 0031), without Vue or Nuxt: what its pages declare in their meta, and the acts they give them. Tested by
// `pnpm test`.
import type { PageCommands } from "~/utils/keys";
import { tk } from "../../../../app/utils/i18n.ts";
import { type CardArtifact, cardArtifactIsImage } from "./cards.ts";

/** The command that unfolds, or folds, the wider contexts of the questionnaire's current deposit (`c`; card 61). The card's tab and the questionnaire's artifact page both declare it. */
export const CARD_QUESTION_CONTEXT = { id: "card.question.context", label: tk("card.commands.questionContext"), icon: "i-lucide-chevrons-up-down", keys: ["c"] } as const;

/** The commands of a card's dag: back to the whole DAG from a box (Échap), and the next box that waits for the Director (no key of its own). */
const CARD_DAG_BACK = { id: "card.dag.back", label: tk("card.commands.dagBack"), icon: "i-lucide-network", keys: ["escape"] } as const;
const CARD_DAG_NEXT = { id: "card.dag.next", label: tk("card.commands.dagNext"), icon: "i-lucide-arrow-right-to-line", keys: [] } as const;
/** Moving in the DAG in full: the arrows follow the links (left, the box this one needs; right, the one it unblocks) and go along a level (up, down), the box chosen taking the focus, so that Enter, on a button, enters it. The dag gives their acts. */
const CARD_DAG_MOVES = [
  { id: "card.dag.need", label: tk("card.commands.dagNeed"), icon: "i-lucide-arrow-left", keys: ["arrowleft"] },
  { id: "card.dag.unblock", label: tk("card.commands.dagUnblock"), icon: "i-lucide-arrow-right", keys: ["arrowright"] },
  { id: "card.dag.prev", label: tk("card.commands.dagPrevious"), icon: "i-lucide-arrow-up", keys: ["arrowup"] },
  { id: "card.dag.after", label: tk("card.commands.dagAfter"), icon: "i-lucide-arrow-down", keys: ["arrowdown"] },
] as const;

/** Strike what is selected in a text (⌫): the text gives its act while a selection is picked (`review.pick`), the page hands it to the keymap; with no selection, ⌫ is left to the browser. The card's tab and the artifact's page both declare it. */
const CARD_TEXT_STRIKE = { id: "card.text.strike", label: tk("card.commands.textStrike"), icon: "i-lucide-strikethrough", keys: ["backspace"] } as const;

/** The focus of the open artifact (`f`): the card's page gives it its act, and so does an artifact's page where it draws no viewer. */
const CARD_FOCUS = { id: "card.focus", label: tk("card.commands.focus"), icon: "i-lucide-maximize", keys: ["f"] } as const;

/** The Zone mode of the captures' viewer (`z`, card 184) and of a prototype's frame (card 460, a file not pruned away): given an act only where the button can be used (card 542): by the captures region, on the card's tab and the artifact's page, and by the artifact's page for a prototype. */
export const CARD_VIEWER_ZONE = { id: "card.viewer.zone", label: tk("card.commands.viewerZone"), icon: "i-lucide-square-dashed", keys: ["z"] } as const;

/** The card's commands (ADR 0031): the next file (j) and the previous one (k) of the Diff tab, the next hunk (J) and the previous one (K), the next comment (m) and the previous one (M), the file read (v), the focus of the open artifact (f), the Zone mode of the captures (z), pausing the card, the wider contexts of its questionnaire or of the box open (c), and back to the DAG, next box ready. The page declares them in its meta and gives them their acts. */
export const CARD_COMMANDS: PageCommands = { page: tk("card.one"), list: [
  { id: "card.diff.next", label: tk("card.commands.diffNext"), icon: "i-lucide-chevron-down", keys: ["j"] },
  { id: "card.diff.previous", label: tk("card.commands.diffPrevious"), icon: "i-lucide-chevron-up", keys: ["k"] },
  { id: "card.diff.hunkNext", label: tk("card.commands.diffHunkNext"), icon: "i-lucide-chevrons-down", keys: ["shift+j"] },
  { id: "card.diff.hunkPrevious", label: tk("card.commands.diffHunkPrevious"), icon: "i-lucide-chevrons-up", keys: ["shift+k"] },
  { id: "card.diff.noteNext", label: tk("card.commands.diffNoteNext"), icon: "i-lucide-message-square-arrow-down", keys: ["m"] },
  { id: "card.diff.notePrevious", label: tk("card.commands.diffNotePrevious"), icon: "i-lucide-message-square-arrow-up", keys: ["shift+m"] },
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

/** Full screen for the viewer of an artifact's page (`f`; card 79): on the card's page `f` is the focus (`card.focus`), the artifact's page being one click away. */
const CARD_VIEWER_FULL = { id: "card.viewer.full", label: tk("card.commands.viewerFull"), icon: "i-lucide-maximize", keys: ["f"] } as const;

/** The commands of an artifact's page (a questionnaire, a dag, a viewer): the same `c`, which creates no card there, those of the dag, full screen and the Zone mode. */
export const CARD_ARTIFACT_COMMANDS: PageCommands = { page: tk("card.artifact"), list: [CARD_QUESTION_CONTEXT, CARD_DAG_BACK, CARD_DAG_NEXT, ...CARD_DAG_MOVES, CARD_TEXT_STRIKE, CARD_VIEWER_FULL, CARD_FOCUS, CARD_VIEWER_ZONE] };

/** Whether the page of a version draws a viewer: captures, or an image that is not pruned away, of no prototype, questionnaire, dag or link. */
export const cardArtifactViewed = (form: string, deposit?: Pick<CardArtifact, "name" | "pruned">) =>
  form === "captures" || (!["prototype", "questionnaire", "dag", "link"].includes(form) && !!deposit && !deposit.pruned && cardArtifactIsImage(deposit));

/** The acts of the card's column region (card 497): the previous and the next card of its column, each given only where there is a card to go to (at an end, no act: the key does nothing and the palette does not show it). */
export const cardColumnActs = (column?: { previous?: () => void; next?: () => void }) => ({ "card.column.previous": column?.previous, "card.column.next": column?.next });

/** The acts of the Diff tab, given by its region while it is mounted: `step` (the next and the previous file, only with two files or more to go between, it takes 1 or −1) and `seen` (`v`: the open file read, then the next unseen one, only with a file open) and `hunk` (`J` and `K`, 1 or −1: a hunk of the open file, only with a file open) and `note` (`m` and `M`: a comment, only with a file). */
export const cardDiffActs = (diff?: { step?: (by: number) => void; seen?: () => void; hunk?: (by: 1 | -1) => void; note?: (by: 1 | -1) => void }) => ({
  "card.diff.next": diff?.step && (() => diff.step!(1)), "card.diff.previous": diff?.step && (() => diff.step!(-1)), "card.diff.hunkNext": diff?.hunk && (() => diff.hunk!(1)), "card.diff.hunkPrevious": diff?.hunk && (() => diff.hunk!(-1)), "card.diff.noteNext": diff?.note && (() => diff.note!(1)), "card.diff.notePrevious": diff?.note && (() => diff.note!(-1)), "card.diff.seen": diff?.seen,
});

/** The page's acts: the focus (`f`), only on an artifact (`focus`), `pause`, which puts the card aside or takes it back when it is not archived, and
 *  `context`, given only when the current deposit has a wider context (without it, `c` is « Nouvelle carte »), `back`, given only with a box open
 *  (otherwise Échap is left to the page), `next`, given only when another box waits, and `decide`, given only when a decision awaits. The Diff's are the region's (`cardDiffActs`). */
export const cardActs = (focus?: () => void, pause?: () => void, context?: () => void, back?: () => void, next?: () => void, decide?: () => void, course?: (by: number) => void, forYou?: () => void, parent?: () => void) => ({
  "card.focus": focus, "card.pause": pause, "card.question.context": context, "card.dag.back": back, "card.dag.next": next, "card.decide": decide,
  "card.course.previous": course && (() => course(-1)), "card.course.next": course && (() => course(1)),
  "card.forYou.next": forYou, "card.split.parent": parent,
});
