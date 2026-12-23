// The reads the instance's page is drawn from, each written once: its composable holds it, and the page's meta asks it ahead (`reads`, useRead).
export const instanceReads = (api = useInstanceApi()) => ({
  upkeep: () => ({ key: "instance-upkeep", fetch: () => api.upkeep() }),
  setup: () => ({ key: "instance-setup", fetch: () => api.setup().catch((e) => { if (isNotFound(e)) return null; throw e; }), outside: true }),
  shortcuts: () => ({ key: "instance-shortcuts", fetch: () => api.shortcuts(), outside: true }),
  persona: () => ({ key: "director-persona", fetch: () => api.persona(), outside: true }),
  draft: () => ({ key: "instance-draft", fetch: () => api.draft() }),
  repository: () => ({ key: "instance-repository", fetch: () => api.repository().catch(() => null), outside: true }),
  logins: () => ({ key: "instance-logins", fetch: () => api.logins(), outside: true }),
  artifacts: () => ({ key: "instance-artifacts", fetch: () => api.artifactsFirst(), outside: true }),
});
