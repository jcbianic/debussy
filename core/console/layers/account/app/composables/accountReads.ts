// The reads of the account that every page's header is drawn from, each written once: its composable holds it, and the server asks it ahead (`readAhead`, plugins/first.server.ts).
export const accountReads = (api = useAccountApi()) => ({
  providers: () => ({ key: "account-providers", fetch: () => api.providers().catch(() => null) }),
  quota: (harness = "") => ({ key: harness ? `account-quota-${harness}` : "account-quota", fetch: () => api.quota(harness).catch(() => null) }),
});
