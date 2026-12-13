// The gateway's relay for the account: a function per route, no rule. The shapes are in utils/account.ts.
import type { Account, AccountCheck, AccountKey, AccountLogin, AccountProvider, AccountQuota, AccountPaceKind, AccountPaceMode, AccountQuotaHistory, AccountQuotaPeriod } from "../utils/account";

export const useAccountApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** The harness's account, read when the page opens and after an act, never on a tick: Claude Code is asked (a process, about a second); a key
   * (Mistral Vibe's, in the instance's folder) is a file read, and says only its last four characters, `AccountKey`. */
  show: (harness = "claude") => gateway<Account | AccountKey>("/api/account", { query: { harness } }),
  /** `claude auth login` started in the gateway: the address where to sign in; it then waits for the code. */
  login: (harness = "claude") => gateway<AccountLogin>("/api/account/login", { method: "POST", query: { harness } }),
  /** The code the sign-in page gave (empty: the browser of this machine finished the sign-in), or the key made at the console, given once and
   * never kept here: the account, logged in. */
  code: (code: string, harness = "claude") => gateway<Account | AccountKey>("/api/account/login/code", { method: "POST", query: { harness }, body: { code } }),
  /** What this machine already has for the harness, outside the instance (Claude Code logged in, a Mistral key by its last four characters):
   * read on demand and kept nowhere. */
  found: (harness = "claude") => gateway<Account | AccountKey>("/api/account/found", { query: { harness } }),
  /** Use it: Claude Code's own sign-in opens (the account then says `login`; read it again until `logged_in`), Mistral's key is copied and tried. */
  adopt: (harness = "claude") => gateway<Account | AccountKey>("/api/account/adopt", { method: "POST", query: { harness } }),
  /** The account tried by the smallest run of its CLI (a few seconds, a little of the quota): nothing is kept. */
  check: (harness = "claude") => gateway<AccountCheck>("/api/account/check", { method: "POST", query: { harness } }),
  /** The login of an MCP server (`claude mcp login`) started in the gateway: the address of its page, and what it waits for (`wants`). */
  connect: (server: string) => gateway<AccountLogin>(`/api/account/mcp/${encodeURIComponent(server)}/login`, { method: "POST" }),
  /** The login of that server stopped, if one is under way (« Annuler »). */
  connectCancel: (server: string) => gateway<unknown>(`/api/account/mcp/${encodeURIComponent(server)}/login`, { method: "DELETE" }),
  /** What the server's page led to: ends the login of that server. */
  connectCode: (server: string, code: string) => gateway<Account>(`/api/account/mcp/${encodeURIComponent(server)}/login/code`, { method: "POST", body: { code } }),
  logout: (harness = "claude") => gateway<Account | AccountKey>("/api/account/logout", { method: "POST", query: { harness } }),
  /** The account this instance expects, by its email ("" none): the account, with it. */
  expect: (email: string) => gateway<Account>("/api/account/expected", { method: "PUT", body: { email } }),
  /** The harnesses with an account, each with whether the instance added it: the ledger, cheap. */
  providers: () => gateway<AccountProvider[]>("/api/account/providers"),
  /** The provider added to the instance (idempotent), then taken off: `remove` logs it out and is refused (409 RUNNING) while a session of it runs. */
  addProvider: (harness: string) => gateway<AccountProvider>(`/api/account/providers/${encodeURIComponent(harness)}`, { method: "PUT" }),
  removeProvider: (harness: string) => gateway<unknown>(`/api/account/providers/${encodeURIComponent(harness)}`, { method: "DELETE" }),
  /** The quota as Debussy last read it: the ledger and a small file, cheap. */
  quota: (harness = "") => gateway<AccountQuota>("/api/account/quota", harness ? { query: { harness } } : undefined),
  /** The pace asked of the quota (burn, or target on a window): the quota, with it. */
  pace: (mode: AccountPaceMode, kind: AccountPaceKind) => gateway<AccountQuota>("/api/account/pace", { method: "PUT", body: { mode, kind } }),
  /** A person looks: a stale quota is read again by the probe (a tiny run of Claude Code, a few seconds), at most once per 30 min;
   * `force`: now. `harness: "vibe"`: Mistral's month, asked of Mistral (no process, nothing spent: `force` only reads it again). */
  probe: (force = false, harness = "") => gateway<AccountQuota>("/api/account/quota/probe", { method: "POST", body: { force }, ...(harness ? { query: { harness } } : {}) }),
  /** The quota over the period, as the engine's pass kept it: the ledger, cheap. */
  history: (period: AccountQuotaPeriod) => gateway<AccountQuotaHistory>("/api/account/quota/history", { query: { period } }),
});
