import type { AccountLogin } from "../utils/account";

export function useAccountConnect(server: () => string) {
  const api = useAccountApi();
  const login = ref<AccountLogin | null>(null);
  const done = ref(false);
  const starting = useAct();
  const sending = useAct();
  const start = () => starting.run(async () => { sending.failure.value = ""; done.value = false; login.value = await api.connect(server()); });
  const send = (code: string) => sending.run(async () => { await api.connectCode(server(), code); login.value = null; done.value = true; });
  const cancel = async () => { if (login.value || starting.busy.value) { login.value = null; await api.connectCancel(server()).catch(() => undefined); } };
  return { login, done, start, cancel, starting: starting.busy, send, sending: sending.busy, failure: computed(() => starting.failure.value || sending.failure.value) };
}
