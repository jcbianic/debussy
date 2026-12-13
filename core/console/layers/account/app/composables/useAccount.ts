// The account, for the layout (the header's popover reads it when it opens, and logs Claude Code out): read under the key "account", which
// the Compte page's section (useAccountProvider) shares. `immediate: false`: the caller reads it (`reload`) when it needs it.

export function useAccount(o: { immediate?: boolean } = {}) {
  const tongue = useTongue();
  const api = useAccountApi();
  const asyncData = useRead("account", () => api.show(), { immediate: o.immediate ?? true });
  const { data: account, error, refresh } = asyncData;
  /** Why the account cannot be read (Claude Code does not answer, or the gateway), in words. */
  const unreadable = computed(() => (error.value ? errorText(error.value, tongue.value) : ""));
  const leaving = useAct();
  const logout = () => leaving.run(async () => { account.value = await api.logout(); });
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, account, unreadable, reload: refresh, logout, leaving: leaving.busy, logoutFailure: leaving.failure };
}
