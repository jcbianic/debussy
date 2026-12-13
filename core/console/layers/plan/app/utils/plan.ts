// The Plan brick's pure model in the console: the shapes the gateway returns (GET /plan) and what the sorting form is made of. What the brick
// decided (which intakes are raw, in which order) is shown, never recomputed. Without Vue or Nuxt; tested by `pnpm test`.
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
export type PlanProgress = NonNullable<PlanIntake["progress"]>;
export type PlanFeatureView = Schemas["FeatureView"];
export type PlanRelease = Schemas["ReleaseView"];
export type PlanTile = PlanView["columns"][number]["tiles"][number];
export type PlanRow = NonNullable<PlanView["rows"]>[number];
export type PlanRecruit = Schemas["PlanRecruit"];
export type PlanTalks = Schemas["Talks"];
export type PlanTold = Schemas["Told"];
/** Who a message to a recruit is for: a conversation by its name, or a new one; none: the newest not archived. */
export interface PlanTalkAim { conversation?: string; new?: boolean }

/** The panel of a recruit's conversation: who, and where (the plan's name, in the reader's language). */
export const planTalkTitle = (agent: string, place: string): string => `${agent} · ${place}`;

/** What the panel says of the rights of the recruit it talks to. The word is the brick's (`Talks.read_only`: `declared` or `real`): the console only phrases it. */
export const planTalkContext = (readOnly: PlanTalks["read_only"], { t }: Tongue): string =>
  readOnly === "declared" ? t("plan.talk.contextDeclared") : t("plan.talk.context");

/** What the form of a ranking says for the feature: none, one the plan has (its key), or a new one to make first. */
export const PLAN_NEW_FEATURE = "__new";

/** What the ranking form says of the feature: none (empty), one the plan has, or a new one (`PLAN_NEW_FEATURE`) with its title and destination. */
export interface PlanFeatureChoice { feature: string; title: string; destination: string }

/** A tile's key: its feature's or its intake's, what a drag carries and a drop is addressed by. */
export const planTileKey = (tile: PlanTile): string => tile.feature?.key ?? tile.intake?.key ?? "";

/** The intakes among some tiles (the grid's tiles are features and intakes when it has no rows). */
export const planIntakes = (tiles: readonly PlanTile[]): PlanIntake[] => tiles.flatMap((t) => (t.intake ? [t.intake] : []));

/** The features the plan has, read from the tiles of a cut with no rows (every feature is one, in a column, and none is in the live one). */
export const planFeatures = (view: Pick<PlanView, "columns"> | undefined): PlanFeatureView[] =>
  (view?.columns ?? []).flatMap((c) => c.tiles).flatMap((t) => (t.feature ? [t.feature] : []));

/** A row of « À armer pour vous »: an intake the brick says is the caller's (`PlanView.yours`), the title of its feature, its blockers (all finished). */
export interface PlanForYouRow { intake: PlanIntake; feature: string; blockers: readonly PlanBlocker[] }

/** The rows of « À armer pour vous », as the brick gave them: it decided which intakes are the caller's, the console only names their feature. */
export function planForYou(view: Pick<PlanView, "columns" | "yours"> | undefined): PlanForYouRow[] {
  const features = planFeatures(view);
  return (view?.yours ?? []).map((intake) => ({ intake, feature: features.find((f) => f.key === intake.feature)?.title ?? "", blockers: intake.blockers ?? [] }));
}

/** The page of a feature (`feature:3`): the one view the Director opens it by. */
export const planFeaturePath = (key: string): string => `/plan/features/${planNumber(key)}`;

/** The number an intake's key says (`intake:3`), what the routes of one intake are addressed by. */
export const planNumber = (key: string): string => key.split(":")[1] ?? "";

/** A board that can take a card, with the types of card it knows: what « ranger » chooses among. */
export interface PlanBoard { id: string; name: string; types: { id: string; label: string }[] }

/** The boards of the listing that can take a card (a board with a problem or a post cannot), as the form offers them. */
export const planBoards = (listing: Pick<Schemas["BoardListing"], "boards"> | undefined): PlanBoard[] =>
  (listing?.boards ?? []).filter((b) => !b.problem && !b.post).map((b) => ({ id: b.id, name: b.name, types: b.types.map((t) => ({ id: t.id, label: t.label })) }));

/** What the Director fills in to rank an intake: where it will be armed, as which type, asking what. */
export interface PlanForm { board: string; type: string; brief: string }

/** The form an intake starts with: its own board, type and brief when it has them, else the first board of the scope that can take a card, else the first board, and its first type. */
export function planForm(intake: Pick<PlanIntake, "board" | "type" | "brief"> | undefined, boards: readonly PlanBoard[], scope: readonly string[] = []): PlanForm {
  const board = boards.find((b) => b.id === intake?.board) ?? boards.find((b) => scope.includes(b.id)) ?? boards[0];
  const type = board?.types.find((t) => t.id === intake?.type) ?? board?.types[0];
  return { board: board?.id ?? "", type: type?.id ?? "", brief: intake?.brief ?? "" };
}

/** The same form on another board: the types are the board's, so the type goes back to its first. */
export const planFormOn = (form: PlanForm, board: string, boards: readonly PlanBoard[]): PlanForm =>
  ({ ...form, board, type: boards.find((b) => b.id === board)?.types[0]?.id ?? "" });

/** The reasons an intake is dropped for, as the Director picks one (a key each, a number each). */
export const PLAN_MOTIVES: readonly { id: string; label: MessageKey }[] = [
  { id: "done", label: tk("plan.drop.done") },
  { id: "scope", label: tk("plan.drop.scope") },
  { id: "duplicate", label: tk("plan.drop.duplicate") },
  { id: "other", label: tk("plan.drop.other") },
];

/** The reason the plan keeps: the motive said in the reader's words, then what they added. */
export const planReason = (motive: string, note: string): string => (note.trim() ? `${motive} : ${note.trim()}` : motive);

const TRIAGE_WORDS: Record<string, MessageKey> = { raw: tk("plan.intake.raw"), unclear: tk("plan.intake.unclear"), ready: tk("plan.intake.ready") };
/** The word of an intake's sorting; the state itself when the plan has one this console does not know. */
export const planTriageWord = (triage: string, blocked = false): MessageKey | null => (blocked && triage === "ready" ? tk("plan.intake.blocked") : TRIAGE_WORDS[triage] ?? null);

/** The motive picked to drop an intake, and what was added to it. */
export interface PlanMotive { id: string; note: string }

const PHASE_WORDS: Record<string, MessageKey> = { working: tk("plan.phase.working"), finished: tk("plan.phase.finished"), failed: tk("plan.phase.failed"), archived: tk("plan.phase.archived") };
/** The word of what an armed intake reads of its card (working, finished, failed, archived); the phase itself when the plan has one this console does not know. */
export const planPhaseWord = (phase: string): MessageKey | null => PHASE_WORDS[phase] ?? null;

const RELEASE_WORDS: Record<string, MessageKey> = { open: tk("plan.release.open"), ready: tk("plan.release.ready"), delivered: tk("plan.release.delivered"), reopened: tk("plan.release.reopened") };
/** The word of a release's state (open, ready, delivered, reopened); the state itself when the plan has one this console does not know. */
export const planReleaseWord = (state: string): MessageKey | null => RELEASE_WORDS[state] ?? null;

/** What the plan reads at the cut by release, with no rows: the one cut the releases' region reads, and the key of its poll (the road's, at that cut). */
const PLAN_RELEASE_CUT = { columns: "release", rows: "none", scope: "all" } as const;
/** The same cut, limited to `boards` (the releases a scope keeps). */
export const planReleaseCut = (boards: string[] = []) => ({ ...PLAN_RELEASE_CUT, boards });
