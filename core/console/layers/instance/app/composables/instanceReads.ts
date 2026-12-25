// The reads the instance's page is drawn from, each written once: its composable holds it, and the page's meta asks it ahead (`reads`, useRead).
import { copiedKey } from "../utils/palettes";

export const instanceReads = (api = useInstanceApi()) => ({
  about: () => ({ key: "instance", fetch: () => api.about(), outside: true }),
  upkeep: () => ({ key: "instance-upkeep", fetch: () => soon(api.upkeep()) }),   // a library whose copy is behind has it wait for the network
  setup: () => ({ key: "instance-setup", fetch: () => api.setup().catch((e) => { if (isNotFound(e)) return null; throw e; }) }),
  shortcuts: () => ({ key: "instance-shortcuts", fetch: () => api.shortcuts(), outside: true }),
  extensions: () => ({ key: "instance-extensions", fetch: () => api.extensions(), outside: true }),
  persona: () => ({ key: "director-persona", fetch: () => api.persona(), outside: true }),
  conversations: () => ({ key: "instance-conversations", fetch: () => api.conversations() }),
  conversationCounts: () => ({ key: "instance-conversation-counts", fetch: () => api.conversationCounts() }),
  draft: () => ({ key: "instance-draft", fetch: () => api.draft() }),
  logins: () => ({ key: "instance-logins", fetch: () => api.logins(), outside: true }),
  artifacts: () => ({ key: "instance-artifacts", fetch: () => api.artifactsFirst(), outside: true }),
  update: () => ({ key: "instance-update", fetch: () => soon(api.update().catch(() => null)), outside: true }),
  repository: () => ({ key: "instance-repository", fetch: () => soon(api.repository().catch(() => null)), outside: true }),
  /** The Library's skins (useLibraryRead). */
  palettes: () => ({ key: copiedKey("palettes"), fetch: () => soon(api.palettes()), outside: true }),
  styles: () => ({ key: copiedKey("styles"), fetch: () => soon(api.styles()), outside: true }),
});
