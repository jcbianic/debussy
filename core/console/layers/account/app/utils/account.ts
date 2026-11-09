// The account's pure model in the console: the shapes the gateway returns (GET /account, POST /account/login) and what is said of
// them. Without Vue or Nuxt; tested by `pnpm test`.
import type { Schemas } from "~/utils/gateway.gen";
import type { Tone } from "~/utils/tone";

/** The Claude Code account the sessions run under; `login`: a login under way, waiting for its code. */
export type Account = Schemas["Account"];
/** A login under way: the address where the person signs in, and how (a Claude subscription, or the Anthropic Console). */
export type AccountLogin = Schemas["Login"];
export type AccountMethod = AccountLogin["method"];

/** The two ways to log Claude Code in, in the order they are offered. */
export const ACCOUNT_METHODS: readonly { id: AccountMethod; label: string; hint: string }[] = [
  { id: "claudeai", label: "Abonnement Claude", hint: "Pro, Max, Team… : les sessions consomment le quota de l'abonnement" },
  { id: "console", label: "Console Anthropic", hint: "Facturée à l'usage de l'API" },
];

const PLANS: Record<string, string> = { pro: "Claude Pro", max: "Claude Max", team: "Claude Team", enterprise: "Claude Enterprise" };
const PROVIDERS: Record<string, string> = { firstParty: "Anthropic", bedrock: "Amazon Bedrock", vertex: "Google Vertex AI", foundry: "Microsoft Foundry" };

export interface Fact { label: string; value: string; mono?: boolean }

/** What the account says in one pill: logged in (as whom), or not, which stops the sessions. */
export function accountVerdict(a: Account): { tone: Tone; text: string } {
  if (!a.logged_in) return { tone: "bad", text: "Non connecté" };
  return { tone: "ok", text: a.email ? `Connecté : ${a.email}` : "Connecté" };
}

/** The facts of a logged-in account, in the order they are read; what Claude Code does not say is left out. */
export function accountFacts(a: Account): Fact[] {
  const facts: Fact[] = [
    { label: "Email", value: a.email },
    { label: "Organisation", value: a.organization },
    { label: "Offre", value: PLANS[a.plan] ?? a.plan },
    { label: "Fournisseur", value: PROVIDERS[a.provider] ?? a.provider },
    { label: "Méthode", value: a.method, mono: true },
    { label: "Expire", value: a.expires_at, mono: true },
  ];
  return facts.filter((f) => f.value !== "");
}
