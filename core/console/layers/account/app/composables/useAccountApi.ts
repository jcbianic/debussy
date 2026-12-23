import type { Account, AccountCheck, AccountKey, AccountLogin, AccountProvider, AccountQuota, AccountPaceKind, AccountPaceMode, AccountQuotaHistory, AccountQuotaPeriod } from "../utils/account";

export const useAccountApi = (gateway = useGateway()) => ({   // with the Director's session (ADR 0027)
  /** read when the page opens and after an act, never on a tick: Claude Code is a process (about a second); a Mistral key is a file read and says only its last four characters */
  show: (harness = "claude") => gateway<Account | AccountKey>("/api/account", { query: { harness } }),
  login: (harness = "claude") => gateway<AccountLogin>("/api/account/login", { method: "POST", query: { harness } }),
  /** a key made at the console is given once and never kept here */
  code: (code: string, harness = "claude") => gateway<Account | AccountKey>("/api/account/login/code", { method: "POST", query: { harness }, body: { code } }),
  found: (harness = "claude") => gateway<Account | AccountKey>("/api/account/found", { query: { harness } }),
  /** Claude Code's sign-in opens (read the account again until `logged_in` with no `login` under way); Mistral's key is copied and tried */
  adopt: (harness = "claude") => gateway<Account | AccountKey>("/api/account/adopt", { method: "POST", query: { harness } }),
  check: (harness = "claude") => gateway<AccountCheck>("/api/account/check", { method: "POST", query: { harness } }),
  connect: (server: string) => gateway<AccountLogin>(`/api/account/mcp/${encodeURIComponent(server)}/login`, { method: "POST" }),
  connectCancel: (server: string) => gateway<unknown>(`/api/account/mcp/${encodeURIComponent(server)}/login`, { method: "DELETE" }),
  connectCode: (server: string, code: string) => gateway<Account>(`/api/account/mcp/${encodeURIComponent(server)}/login/code`, { method: "POST", body: { code } }),
  logout: (harness = "claude") => gateway<Account | AccountKey>("/api/account/logout", { method: "POST", query: { harness } }),
  expect: (email: string) => gateway<Account>("/api/account/expected", { method: "PUT", body: { email } }),
  providers: () => gateway<AccountProvider[]>("/api/account/providers"),
  addProvider: (harness: string) => gateway<AccountProvider>(`/api/account/providers/${encodeURIComponent(harness)}`, { method: "PUT" }),
  removeProvider: (harness: string) => gateway<unknown>(`/api/account/providers/${encodeURIComponent(harness)}`, { method: "DELETE" }),
  quota: (harness = "") => gateway<AccountQuota>("/api/account/quota", harness ? { query: { harness } } : undefined),
  pace: (mode: AccountPaceMode, kind: AccountPaceKind) => gateway<AccountQuota>("/api/account/pace", { method: "PUT", body: { mode, kind } }),
  /** a stale quota is read again by the probe (a few seconds), at most once per 30 min; `force`: now; `harness: "vibe"` asks Mistral: no process, nothing spent */
  probe: (force = false, harness = "") => gateway<AccountQuota>("/api/account/quota/probe", { method: "POST", body: { force }, ...(harness ? { query: { harness } } : {}) }),
  history: (period: AccountQuotaPeriod) => gateway<AccountQuotaHistory>("/api/account/quota/history", { query: { period } }),
});
