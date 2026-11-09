// The gateway's relay for the account: a function per route, no rule. The shapes are in utils/account.ts.
import type { Account, AccountLogin, AccountMethod } from "../utils/account";

export const useAccountApi = () => ({
  /** Claude Code is asked (a process, about a second): read when the page opens and after an act, never on a tick. */
  show: () => $fetch<Account>("/api/account"),
  /** `claude auth login` started in the gateway: the address where to sign in; it then waits for the code. */
  login: (method: AccountMethod) => $fetch<AccountLogin>("/api/account/login", { method: "POST", body: { method } }),
  /** The code the sign-in page gave (empty: the browser of this machine finished the sign-in): the account, logged in. */
  code: (code: string) => $fetch<Account>("/api/account/login/code", { method: "POST", body: { code } }),
  logout: () => $fetch<Account>("/api/account/logout", { method: "POST" }),
});
