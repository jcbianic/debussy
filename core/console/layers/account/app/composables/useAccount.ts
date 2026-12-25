export function useAccount(o: { immediate?: boolean } = {}) {
  const tongue = useTongue();
  const api = useAccountApi();
  const asyncData = useRead(...readOf(accountReads(api).account()), { immediate: o.immediate ?? true });
  const { data: account, error, refresh } = asyncData;
  const unreadable = computed(() => (error.value ? errorText(error.value, tongue.value) : ""));
  const leaving = useAct();
  const logout = () => leaving.run(async () => { account.value = await api.logout(); });
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, account, unreadable, reload: refresh, logout, leaving: leaving.busy, logoutFailure: leaving.failure };
}
