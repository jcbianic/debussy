import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type BoardIssueGroup = Schemas["IssueGroupView"];
export interface BoardGroupForm { id: string; label: string; kind: string; labels: string; state: string; assignee: string; milestone: string; status: string; repository: string }
export type BoardRepository = Schemas["RepositoryView"];
export const emptyBoardGroup = (kind = "issues"): BoardGroupForm =>
  ({ id: "", label: "", kind, labels: "", state: "open", assignee: kind === "pulls" ? "" : "@me", milestone: "", status: "", repository: "" });
export const BOARD_ISSUE_STATES: { value: string; label: MessageKey }[] = [{ value: "open", label: tk("board.issue.states.open") }, { value: "closed", label: tk("board.issue.states.closed") }, { value: "all", label: tk("board.issue.states.all") }];
export const boardIssueStateText = (state: string, { label }: Tongue): string => { const s = BOARD_ISSUE_STATES.find((x) => x.value === state); return s ? label(s.label) : state; };
export const boardGroupForm = (g: BoardIssueGroup): BoardGroupForm => ({ id: g.id, label: g.label, kind: g.kind, labels: g.labels.join(", "), state: g.state, assignee: g.assignee, milestone: g.milestone, status: g.status, repository: g.connected ? g.repository : "" });
export const toBoardGroupRequest = (f: BoardGroupForm): Schemas["GroupIssues"] => {
  const pulls = f.kind === "pulls";
  return { ...f, id: f.id.trim(), label: f.label.trim(), labels: pulls ? f.labels.split(",").map((l) => l.trim()).filter(Boolean) : [], milestone: pulls ? "" : f.milestone, status: pulls ? "" : f.status };
};
export type BoardArmable = Schemas["ArmableIssues"];
export type BoardIssue = Schemas["IssueView"];
/** The form of a card armed from an issue: the group ("" the board's first), the issue chosen (0: none yet), what the list is searched
 * for, and the status it is filtered on (null: not chosen, the group's own; "": any). One issue at a time; the card takes the board's
 * first type. */
export interface BoardArming { group: string; issue: number; query: string; status: string | null }
export const emptyBoardArming = (): BoardArming => ({ group: "", issue: 0, query: "", status: null });
export const toBoardArmRequest = (board: string, f: BoardArming): Schemas["Arm"] => ({ board, group: f.group, issue: f.issue });
export const boardChosenIssue = (armable: BoardArmable | null, f: BoardArming): BoardIssue | null =>
  armable?.issues.find((x) => x.issue.number === f.issue)?.issue ?? null;
export const boardArmingGroup = (groups: readonly BoardIssueGroup[], f: BoardArming): BoardIssueGroup | undefined =>
  groups.find((g) => g.id === f.group) ?? groups[0];
/** The status the list is filtered on: the one chosen in the dialog, or else the group's own ("": any). */
export const boardArmingStatus = (groups: readonly BoardIssueGroup[], f: BoardArming): string => f.status ?? boardArmingGroup(groups, f)?.status ?? "";
export const boardIssueStatus = (i: BoardIssue): string => [...new Set(i.projects.map((p) => p.status).filter(Boolean))].join(", ");
export function boardArmableIssues(armable: BoardArmable, f: BoardArming, status: string) {
  const words = f.query.toLowerCase().replace(/#/g, "").split(/\s+/).filter(Boolean);
  return armable.issues.filter(({ issue: i }) => {
    if (status && !i.projects.some((p) => p.status === status)) return false;
    const text = [String(i.number), i.title, i.body, ...i.labels].join(" ").toLowerCase();
    return words.every((w) => text.includes(w));
  });
}
export function boardIssueFacts(i: BoardIssue, { t }: Tongue): string {
  return [i.state === "closed" ? t("board.issue.closed") : "", i.labels.join(", "), i.assignees.map((a) => `@${a}`).join(" "), i.milestone && t("board.issue.milestone", { name: i.milestone })]
    .filter(Boolean).join(" · ");
}
