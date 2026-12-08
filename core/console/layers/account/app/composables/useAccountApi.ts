// The gateway's relay for the account: a function per route, no rule. The shapes are in utils/account.ts.
import type { Account, AccountCheck, AccountKey, AccountLogin, AccountQuota, AccountPaceKind, AccountPaceMode, AccountQuotaHistory, AccountQuotaPeriod } from "../utils/account";

export const useAccountApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** Claude Code is asked (a process, about a second): read when the page opens and after an act, never on a tick. */
  show: () => gateway<Account>("/api/account"),
  /** Mistral Vibe's account, the key in the instance's folder: no process, a file read. */
  showKey: () => gateway<AccountKey>("/api/account", { query: { harness: "vibe" } }),
  /** A Mistral login started: the console's address, and the key it waits for. */
  loginKey: () => gateway<AccountLogin>("/api/account/login", { method: "POST", query: { harness: "vibe" } }),
  /** The key made at the console, given once: the account, logged in (its last four characters only). It never comes back. */
  codeKey: (key: string) => gateway<AccountKey>("/api/account/login/code", { method: "POST", query: { harness: "vibe" }, body: { code: key } }),
  logoutKey: () => gateway<AccountKey>("/api/account/logout", { method: "POST", query: { harness: "vibe" } }),
  /** The key tried by the smallest run of Vibe (a few seconds, a few tokens): nothing is kept. */
  checkKey: () => gateway<AccountCheck>("/api/account/check", { method: "POST", query: { harness: "vibe" } }),
  /** `claude auth login` started in the gateway: the address where to sign in; it then waits for the code. */
  login: () => gateway<AccountLogin>("/api/account/login", { method: "POST" }),
  /** The code the sign-in page gave (empty: the browser of this machine finished the sign-in): the account, logged in. */
  code: (code: string) => gateway<Account>("/api/account/login/code", { method: "POST", body: { code } }),
  /** The login of an MCP server (`claude mcp login`) started in the gateway: the address of its page, and what it waits for (`wants`). */
  connect: (server: string) => gateway<AccountLogin>(`/api/account/mcp/${encodeURIComponent(server)}/login`, { method: "POST" }),
  /** The login of that server stopped, if one is under way (« Annuler »). */
  connectCancel: (server: string) => gateway<unknown>(`/api/account/mcp/${encodeURIComponent(server)}/login`, { method: "DELETE" }),
  /** What the server's page led to: ends the login of that server. */
  connectCode: (server: string, code: string) => gateway<Account>(`/api/account/mcp/${encodeURIComponent(server)}/login/code`, { method: "POST", body: { code } }),
  logout: () => gateway<Account>("/api/account/logout", { method: "POST" }),
  /** The account this instance expects, by its email ("" none): the account, with it. */
  expect: (email: string) => gateway<Account>("/api/account/expected", { method: "PUT", body: { email } }),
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
