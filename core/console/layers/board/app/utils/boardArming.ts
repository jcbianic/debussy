// Arming a card from an issue, without Vue or Nuxt: a board's groups of issues, the form that arms one, and what an issue says of
// itself. Tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

/** An issue group of the board: its criteria, and those criteria in words (`criteria`), computed by the brick. */
export type BoardIssueGroup = Schemas["IssueGroupView"];
/** An issue group as its form sets it (PUT /boards/{id}/groups): open issues assigned to @me by default. */
/** The form of a group; `kind`: `issues`, or `pulls` (the open pull requests that carry all its `labels`, typed comma-separated);
 * `repository`: the id of the board's repository it reads, empty: the default one. */
export interface BoardGroupForm { id: string; label: string; kind: string; labels: string; state: string; assignee: string; milestone: string; status: string; repository: string }
export type BoardRepository = Schemas["RepositoryView"];
/** An empty form: issues assigned to @me by default; a pull request group is assigned to no one (a hand-over is not the Director's). */
export const emptyBoardGroup = (kind = "issues"): BoardGroupForm =>
  ({ id: "", label: "", kind, labels: "", state: "open", assignee: kind === "pulls" ? "" : "@me", milestone: "", status: "", repository: "" });
/** The states a group may filter on, in words. */
export const BOARD_ISSUE_STATES: { value: string; label: MessageKey }[] = [{ value: "open", label: tk("board.issue.states.open") }, { value: "closed", label: tk("board.issue.states.closed") }, { value: "all", label: tk("board.issue.states.all") }];
export const boardIssueStateText = (state: string, { label }: Tongue): string => { const s = BOARD_ISSUE_STATES.find((x) => x.value === state); return s ? label(s.label) : state; };
/** A group's form filled from the group, to change its label or filters. */
export const boardGroupForm = (g: BoardIssueGroup): BoardGroupForm => ({ id: g.id, label: g.label, kind: g.kind, labels: g.labels.join(", "), state: g.state, assignee: g.assignee, milestone: g.milestone, status: g.status, repository: g.connected ? g.repository : "" });
/** What the gateway receives (PUT /boards/{id}/groups): the labels as a list, and for a pull request group neither milestone nor status. */
export const toBoardGroupRequest = (f: BoardGroupForm): Schemas["GroupIssues"] => {
  const pulls = f.kind === "pulls";
  return { ...f, id: f.id.trim(), label: f.label.trim(), labels: pulls ? f.labels.split(",").map((l) => l.trim()).filter(Boolean) : [], milestone: pulls ? "" : f.milestone, status: pulls ? "" : f.status };
};
/** The issues of one of the board's groups, read on GitHub now, each with the card armed from it (GET /cards/board/{id}/issues). */
export type BoardArmable = Schemas["ArmableIssues"];
export type BoardIssue = Schemas["IssueView"];
/** The form of a card armed from an issue: the group ("" the board's first), the issue chosen (0: none yet), what the list is searched
 * for, and the status it is filtered on (null: not chosen, the group's own; "": any). One issue at a time; the card takes the board's
 * first type. */
export interface BoardArming { group: string; issue: number; query: string; status: string | null }
export const emptyBoardArming = (): BoardArming => ({ group: "", issue: 0, query: "", status: null });
/** What the gateway receives (POST /cards/arm). */
export const toBoardArmRequest = (board: string, f: BoardArming): Schemas["Arm"] => ({ board, group: f.group, issue: f.issue });
/** The issue the form chose, among those read (null: none chosen, or not read). */
export const boardChosenIssue = (armable: BoardArmable | null, f: BoardArming): BoardIssue | null =>
  armable?.issues.find((x) => x.issue.number === f.issue)?.issue ?? null;
/** The form's group: the one it names, or the board's first. */
export const boardArmingGroup = (groups: readonly BoardIssueGroup[], f: BoardArming): BoardIssueGroup | undefined =>
  groups.find((g) => g.id === f.group) ?? groups[0];
/** The status the list is filtered on: the one chosen in the dialog, or else the group's own ("": any). */
export const boardArmingStatus = (groups: readonly BoardIssueGroup[], f: BoardArming): string => f.status ?? boardArmingGroup(groups, f)?.status ?? "";
/** The statuses an issue has on its projects, in a line (empty: it is on none). */
export const boardIssueStatus = (i: BoardIssue): string => [...new Set(i.projects.map((p) => p.status).filter(Boolean))].join(", ");
/** The issues the list shows: those with the status chosen on one of their projects, and whose number, title, text or labels hold the
 * words searched (all of them, whatever their case). */
export function boardArmableIssues(armable: BoardArmable, f: BoardArming, status: string) {
  const words = f.query.toLowerCase().replace(/#/g, "").split(/\s+/).filter(Boolean);
  return armable.issues.filter(({ issue: i }) => {
    if (status && !i.projects.some((p) => p.status === status)) return false;
    const text = [String(i.number), i.title, i.body, ...i.labels].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}
/** What an issue says besides its title, in a line: its labels, whom it is assigned to, its milestone, and whether it is closed. */
export function boardIssueFacts(i: BoardIssue, { t }: Tongue): string {
  return [i.state === "closed" ? t("board.issue.closed") : "", i.labels.join(", "), i.assignees.map((a) => `@${a}`).join(" "), i.milestone && t("board.issue.milestone", { name: i.milestone })]
    .filter(Boolean).join(" · ");
}
