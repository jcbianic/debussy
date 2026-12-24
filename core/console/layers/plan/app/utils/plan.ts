// what the brick decided (which intakes are raw, in which order) is shown, never recomputed
import type { Schemas } from "~/utils/gateway.gen";
import type { Tongue } from "../../../../app/utils/format.ts";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";

export type PlanView = Schemas["PlanView"];
export type PlanIntake = Schemas["IntakeView"];
export type PlanChange = Schemas["PlanChange-Input"];
export type PlanChanged = Schemas["Changed"];
export type PlanIssue = Schemas["PlanIssue"];
export type PlanIssues = Schemas["PlanIssues"];
export type PlanAddressee = Schemas["PlanAddressee"];
export type PlanArming = Schemas["PlanArming"];
export type PlanBlocker = Schemas["BlockerView"];
export type PlanFeatureView = Schemas["FeatureView"];
export type PlanRelease = Schemas["ReleaseView"];
export type PlanTile = PlanView["columns"][number]["tiles"][number];
export type PlanRecruit = Schemas["PlanRecruit"];
export type PlanTalks = Schemas["Talks"];
export type PlanTold = Schemas["Told"];
export interface PlanTalkAim { conversation?: string; new?: boolean }

export const planTalkTitle = (agent: string, place: string): string => `${agent} · ${place}`;

/** What the panel says of the rights of the recruit it talks to. The word is the brick's (`Talks.read_only`: `declared` or `real`): the console only phrases it. */
export const planTalkContext = (readOnly: PlanTalks["read_only"], { t }: Tongue): string =>
  readOnly === "declared" ? t("plan.talk.contextDeclared") : t("plan.talk.context");

export const PLAN_NEW_FEATURE = "__new";

export interface PlanFeatureChoice { feature: string; title: string; destination: string }

export const planTileKey = (tile: PlanTile): string => tile.feature?.key ?? tile.intake?.key ?? "";

export const planIntakes = (tiles: readonly PlanTile[]): PlanIntake[] => tiles.flatMap((t) => (t.intake ? [t.intake] : []));

export const planFeatures = (view: Pick<PlanView, "columns"> | undefined): PlanFeatureView[] =>
  (view?.columns ?? []).flatMap((c) => c.tiles).flatMap((t) => (t.feature ? [t.feature] : []));

export interface PlanForYouRow { intake: PlanIntake; feature: string; blockers: readonly PlanBlocker[] }

/** The rows of « À armer pour vous », as the brick gave them: it decided which intakes are the caller's, the console only names their feature. */
export function planForYou(view: Pick<PlanView, "columns" | "yours"> | undefined): PlanForYouRow[] {
  const features = planFeatures(view);
  return (view?.yours ?? []).map((intake) => ({ intake, feature: features.find((f) => f.key === intake.feature)?.title ?? "", blockers: intake.blockers ?? [] }));
}

export const planFeaturePath = (key: string): string => `/plan/features/${planNumber(key)}`;

export const planNumber = (key: string): string => key.split(":")[1] ?? "";

export interface PlanBoard { id: string; name: string; types: { id: string; label: string }[] }

/** The boards of the listing that can take a card (a board with a problem or a post cannot), as the form offers them. */
export const planBoards = (listing: Pick<Schemas["BoardListing"], "boards"> | undefined): PlanBoard[] =>
  (listing?.boards ?? []).filter((b) => !b.problem && !b.post).map((b) => ({ id: b.id, name: b.name, types: b.types.map((t) => ({ id: t.id, label: t.label })) }));

export type PlanLooks = Readonly<Record<string, { icon: string; color: string }>>;

/** Each board's icon and colour by its id: what its mark is drawn from beside its name. */
export const planLooks = (listing: Pick<Schemas["BoardListing"], "boards"> | undefined): PlanLooks =>
  Object.fromEntries((listing?.boards ?? []).map((b) => [b.id, { icon: `i-lucide-${b.icon}`, color: b.color }]));

export interface PlanForm { board: string; type: string; brief: string }

/** The type a form takes without being asked: the board's only one, else none, for the Director chooses (ADR 0110, D2). */
const onlyType = (board: PlanBoard | undefined): string => (board?.types.length === 1 ? board.types[0]!.id : "");

/** The form an intake starts with: its own board, type and brief when it has them, else the board of a scope of one board, else none: nothing is chosen in the Director's place. */
export function planForm(intake: Pick<PlanIntake, "board" | "type" | "brief"> | undefined, boards: readonly PlanBoard[], scope: readonly string[] = []): PlanForm {
  const board = boards.find((b) => b.id === intake?.board) ?? (scope.length === 1 ? boards.find((b) => b.id === scope[0]) : undefined);
  const type = board?.types.find((t) => t.id === intake?.type)?.id ?? onlyType(board);
  return { board: board?.id ?? "", type, brief: intake?.brief ?? "" };
}

/** The form once its intake says something else: the board with its type, and the brief, each follows it unless the Director changed it. */
export const planFormNext = (form: PlanForm, before: PlanForm, now: PlanForm): PlanForm => ({
  ...(form.board === before.board && form.type === before.type ? { board: now.board, type: now.type } : { board: form.board, type: form.type }),
  brief: form.brief === before.brief ? now.brief : form.brief,
});

/** The same form on another board: the types are the board's, so the type is chosen again. */
export const planFormOn = (form: PlanForm, board: string, boards: readonly PlanBoard[]): PlanForm =>
  ({ ...form, board, type: onlyType(boards.find((b) => b.id === board)) });

/** Whether « Ranger : prête » may be done: a board and a type are chosen, and a new feature has its title. */
export const planRankable = (form: PlanForm, feature: PlanFeatureChoice): boolean => !!form.board && !!form.type && (feature.feature !== PLAN_NEW_FEATURE || !!feature.title.trim());

export const PLAN_MOTIVES: readonly { id: string; label: MessageKey }[] = [
  { id: "done", label: tk("plan.drop.done") },
  { id: "scope", label: tk("plan.drop.scope") },
  { id: "duplicate", label: tk("plan.drop.duplicate") },
  { id: "other", label: tk("plan.drop.other") },
];

export const planReason = (motive: string, note: string): string => (note.trim() ? `${motive} : ${note.trim()}` : motive);

const TRIAGE_WORDS: Record<string, MessageKey> = { raw: tk("plan.intake.raw"), unclear: tk("plan.intake.unclear"), ready: tk("plan.intake.ready") };
export const planTriageWord = (triage: string, blocked = false): MessageKey | null => (blocked && triage === "ready" ? tk("plan.intake.blocked") : TRIAGE_WORDS[triage] ?? null);

export interface PlanMotive { id: string; note: string }

const PHASE_WORDS: Record<string, MessageKey> = { working: tk("plan.phase.working"), finished: tk("plan.phase.finished"), failed: tk("plan.phase.failed"), archived: tk("plan.phase.archived") };
export const planPhaseWord = (phase: string): MessageKey | null => PHASE_WORDS[phase] ?? null;

const RELEASE_WORDS: Record<string, MessageKey> = { open: tk("plan.release.open"), ready: tk("plan.release.ready"), delivered: tk("plan.release.delivered"), reopened: tk("plan.release.reopened") };
export const planReleaseWord = (state: string): MessageKey | null => RELEASE_WORDS[state] ?? null;

/** What the plan reads at the cut by release, with no rows: the one cut the releases' region reads, and the key of its poll (the road's, at that cut). */
const PLAN_RELEASE_CUT = { columns: "release", rows: "none", scope: "all" } as const;
export const planReleaseCut = (boards: string[] = []) => ({ ...PLAN_RELEASE_CUT, boards });
