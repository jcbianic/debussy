// The Organisation page in the console, without Vue or Nuxt (ADR 0042, D10): its views, kept in the URL and for the next visit, a command
// each (ADR 0031). The departments and the posts are the brick's (`AgentListing.departments`, `.posts`).
import type { Schemas } from "~/utils/gateway.gen";
import type { PageCommands } from "~/utils/keys";
import { tk, type MessageKey } from "../../../../app/utils/i18n.ts";
import { FRENCH, type Tongue } from "../../../../app/utils/format.ts";

export type AgentDepartment = Schemas["DepartmentView"];
export type AgentPostBox = Schemas["PostBox"];

export type OrganisationView = "posts" | "departments" | "list";
export const ORGANISATION_VIEWS: { id: OrganisationView; label: MessageKey; hint: MessageKey }[] = [
  { id: "posts", label: tk("agent.views.posts"), hint: tk("agent.views.postsHint") },
  { id: "departments", label: tk("agent.views.departments"), hint: tk("agent.views.departmentsHint") },
  { id: "list", label: tk("agent.views.list"), hint: tk("agent.views.listHint") },
];

/** The views to choose from, said in the reader's language. */
export const organisationViews = ({ label }: Tongue = FRENCH): { id: OrganisationView; label: string; hint: string }[] =>
  ORGANISATION_VIEWS.map((v) => ({ id: v.id, label: label(v.label), hint: label(v.hint) }));
type OrganisationQuery = Record<string, string | (string | null)[] | null | undefined>;
const first = (v: OrganisationQuery[string]) => (Array.isArray(v) ? (v[0] ?? "") : (v ?? ""));
/** The views that went (ADR 0071, D4), and the one each leads to: an address or a kept view still names them. */
const FORMER: Record<string, OrganisationView> = { tree: "departments", constellation: "posts" };
const known = (v: string) => ORGANISATION_VIEWS.find((x) => x.id === v)?.id ?? FORMER[v];

/** The view shown: the one the URL asks for, else the one kept from the last visit, else the posts. */
export const organisationView = (query: OrganisationQuery, kept: string): OrganisationView =>
  known(first(query.view)) ?? known(kept) ?? "posts";

/** What goes into the URL for a view: always said, so that an address shows the same view to whoever opens it. */
export const organisationViewQuery = (view: OrganisationView): Record<string, string> => ({ view });

/** The Organisation page's commands (ADR 0031): a view each. The page declares them in its meta and gives them their acts. */
const COMMANDS: PageCommands = { page: tk("agent.organisation"), list: [
  { id: "organisation.posts", label: tk("agent.commands.posts"), icon: "i-lucide-briefcase", keys: ["p"] },
  { id: "organisation.departments", label: tk("agent.commands.departments"), icon: "i-lucide-network", keys: ["d"] },
  { id: "organisation.list", label: tk("agent.commands.list"), icon: "i-lucide-list", keys: ["l"] },
] };
export const ORGANISATION_COMMANDS = COMMANDS;

export const organisationActs = (show: (v: OrganisationView) => void) =>
  Object.fromEntries(ORGANISATION_VIEWS.map((v) => [`organisation.${v.id}`, () => show(v.id)]));
