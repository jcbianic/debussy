// The Mistral Vibe account, for its section of the account page: a key in the instance's folder, so a file read, never a process. Read
// when the page opens; each act answers with the account as it now is. The key goes to the gateway once and is not kept here.

export function useAccountKey() {
  const tongue = useTongue();
  const api = useAccountApi();
  const asyncData = useAsyncData("account-key", () => api.showKey());
  const { data: account, error, refresh } = asyncData;
  const unreadable = computed(() => (error.value ? errorText(error.value, tongue.value) : ""));

  const starting = useAct();
  const login = () => starting.run(async () => {
    const started = await api.loginKey();
    if (account.value) account.value = { ...account.value, login: started };
  });
  const sending = useAct();
  const send = (key: string) => sending.run(async () => { account.value = await api.codeKey(key); check.value = null; });
  const leaving = useAct();
  const logout = () => leaving.run(async () => { account.value = await api.logoutKey(); check.value = null; });
  const checking = useAct();
  const check = ref<Awaited<ReturnType<typeof api.checkKey>> | null>(null);
  const verify = () => checking.run(async () => { check.value = await api.checkKey(); });

  const ready = asyncData.then(() => undefined);
  return { ready, account, unreadable, reload: refresh, login, starting: starting.busy, send, sending: sending.busy,
    loginFailure: computed(() => starting.failure.value || sending.failure.value), logout, leaving: leaving.busy, logoutFailure: leaving.failure,
    verify, checking: checking.busy, check, checkFailure: checking.failure };
}
