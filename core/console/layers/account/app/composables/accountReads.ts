// The reads of the account, each written once: its composable holds it, and the server asks it ahead: the first two for every page's header, which waits for them a moment only (plugins/first.server.ts), and
// each for the page it is the matter of (its meta's `reads`), which is not drawn without.
import type { AccountQuotaPeriod } from "../utils/account";

export const accountReads = (api = useAccountApi()) => ({
  providers: () => ({ key: "account-providers", fetch: () => api.providers().catch(() => null) }),
  quota: (harness = "") => ({ key: harness ? `account-quota-${harness}` : "account-quota", fetch: () => api.quota(harness).catch(() => null) }),
  history: (period: AccountQuotaPeriod) => ({ key: `account-quota:history:${period}`, fetch: () => api.history(period) }),
});
