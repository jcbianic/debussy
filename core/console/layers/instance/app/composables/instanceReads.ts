// The reads the instance's page is drawn from, each written once: its composable holds it, and the page's meta asks it ahead (`reads`, useRead).
export const instanceReads = (api = useInstanceApi()) => ({
  about: () => ({ key: "instance", fetch: () => api.about(), outside: true }),
  upkeep: () => ({ key: "instance-upkeep", fetch: () => api.upkeep() }),
  setup: () => ({ key: "instance-setup", fetch: () => api.setup().catch((e) => { if (isNotFound(e)) return null; throw e; }), outside: true }),
  shortcuts: () => ({ key: "instance-shortcuts", fetch: () => api.shortcuts(), outside: true }),
  persona: () => ({ key: "director-persona", fetch: () => api.persona(), outside: true }),
  conversations: () => ({ key: "instance-conversations", fetch: () => api.conversations() }),
  draft: () => ({ key: "instance-draft", fetch: () => api.draft() }),
  logins: () => ({ key: "instance-logins", fetch: () => api.logins(), outside: true }),
  artifacts: () => ({ key: "instance-artifacts", fetch: () => api.artifactsFirst(), outside: true }),
});
