// The account, for its page: read once when it opens (Claude Code is asked: no polling), then each act answers with the account as
// it now is, so nothing is read twice. `immediate: false`: the caller reads it (`reload`) when it needs it (the header's popover).

export function useAccount(o: { immediate?: boolean } = {}) {
  const tongue = useTongue();
  const api = useAccountApi();
  const asyncData = useAsyncData("account", () => api.show(), { immediate: o.immediate ?? true });
  const { data: account, error, refresh } = asyncData;
  /** Why the account cannot be read (Claude Code does not answer, or the gateway), in words. */
  const unreadable = computed(() => (error.value ? errorText(error.value, tongue.value) : ""));

  const starting = useAct();
  const login = () => starting.run(async () => {
    const started = await api.login();
    if (account.value) account.value = { ...account.value, login: started };
  });
  const sending = useAct();
  const send = (code: string) => sending.run(async () => { account.value = await api.code(code); });
  const leaving = useAct();
  const logout = () => leaving.run(async () => { account.value = await api.logout(); });
  const expecting = useAct();
  const expect = (email: string) => expecting.run(async () => { account.value = await api.expect(email); });

  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, account, unreadable, reload: refresh, login, starting: starting.busy, send, sending: sending.busy,
    loginFailure: computed(() => starting.failure.value || sending.failure.value), logout, leaving: leaving.busy, logoutFailure: leaving.failure,
    expect, expecting: expecting.busy, expectFailure: expecting.failure };
}
