// The login of one MCP server, for its region: at rest, then the address of its page (the login waits in the gateway), then done, or a
// failure that leads back to the start. Nothing is read, nothing kept: a reload forgets « done » (card 352, T5). `server` is read at each act.
import type { AccountLogin } from "../utils/account";

export function useAccountConnect(server: () => string) {
  const api = useAccountApi();
  const login = ref<AccountLogin | null>(null);
  const done = ref(false);
  const starting = useAct();
  const sending = useAct();
  const start = () => starting.run(async () => { sending.failure.value = ""; done.value = false; login.value = await api.connect(server()); });
  const send = (code: string) => sending.run(async () => { await api.connectCode(server(), code); login.value = null; done.value = true; });
  /** The login under way, or its declaration, is stopped in the gateway (a failure there changes nothing for the person who leaves). */
  const cancel = async () => { if (login.value || starting.busy.value) { login.value = null; await api.connectCancel(server()).catch(() => undefined); } };
  return { login, done, start, cancel, starting: starting.busy, send, sending: sending.busy, failure: computed(() => starting.failure.value || sending.failure.value) };
}
