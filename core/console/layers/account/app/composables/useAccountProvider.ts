// takes the harness and nothing else; the quota's key, the header's, is shared
import { isApiKey, isKeyAccount, providerIdentity, providerPhase, providerPill, providerSteps } from "../utils/accountProvider";
import type { Account, AccountCheck, AccountKey } from "../utils/account";

const ADOPT_EVERY = 3_000, ADOPT_MS = 120_000;   // outside the ledger (nothing tells the console that the browser of this machine concluded), for 2 min at most

export function useAccountProvider(harness: string) {
  const tongue = useTongue();
  const { t } = useI18n();
  const api = useAccountApi();
  const asyncData = useRead(providerIdentity(harness).read, () => api.show(harness));
  const { data: account, error, refresh } = asyncData;
  const unreadable = computed(() => (error.value ? errorText(error.value, tongue.value) : ""));
  const { quota, measure, measuring, measureFailure, reload: reloadQuota } = useAccountQuota({ harness: harness as "claude" | "vibe", look: true });
  watch(() => account.value?.expected, () => reloadQuota());

  const starting = useAct();
  const login = () => starting.run(async () => {
    sending.failure.value = "";
    const started = await api.login(harness);
    if (account.value) account.value = { ...account.value, login: started };
  });
  const sending = useAct();
  const send = (code: string) => sending.run(async () => { account.value = await api.code(code, harness); });
  const leaving = useAct();
  const logout = () => leaving.run(async () => { account.value = await api.logout(harness); verifying.value = "idle"; fresh.value = false; checked.value = null; });
  const expecting = useAct();
  const expect = (email: string) => expecting.run(async () => { account.value = await api.expect(email); });
  // read on demand while not connected, nothing is kept; Claude Code's sign-in is then waited for: re-read every 3 s, 2 min at most
  const found = ref<Account | AccountKey | null>(null);
  onMounted(() => { if (!account.value?.logged_in) api.found(harness).then((f) => { found.value = f; }, () => { found.value = null; }); });
  const adopting = useAct();
  const adoptTimedOut = ref(false);
  // a poll of the polling clock: one read is a CLI process, so only while the tab is shown, outside the ledger (nothing tells the console the browser concluded), 2 min at most
  const waiting = ref(false);
  let ended: (() => void) | undefined, waited = 0;
  const stopWaiting = () => { waiting.value = false; ended?.(); ended = undefined; };
  usePolling(async () => {
    account.value = await api.show(harness);
    waited += ADOPT_EVERY;
    if ((account.value.logged_in && !account.value.login) || waited >= ADOPT_MS) stopWaiting();
  }, { ms: ADOPT_EVERY, key: `account-adopt:${harness}`, outside: true, during: () => waiting.value });
  onScopeDispose(stopWaiting);
  const adopt = () => adopting.run(async () => {
    sending.failure.value = ""; adoptTimedOut.value = false;
    account.value = await api.adopt(harness);
    if (!account.value.logged_in || account.value.login) {
      waited = 0;
      await new Promise<void>((done) => { ended = done; waiting.value = true; });
    }
    adoptTimedOut.value = !account.value.logged_in || !!account.value.login;
  });
  const adoptFailure = computed(() => adopting.failure.value || (adoptTimedOut.value ? t("account.found.timeout") : ""));
  const checking = useAct();
  const checked = ref<AccountCheck | null>(null);
  const check = () => checking.run(async () => { checked.value = await api.check(harness); });

  const verifying = ref<"idle" | "running" | "failed">("idle");
  const fresh = ref(false);
  async function verify() {
    if (isApiKey(account.value)) return;   // an API key has no quota to read: « Vérifier » (`check`) is its only check
    verifying.value = "running";
    const ok = await measure();
    verifying.value = ok && !quota.value?.problem ? "idle" : "failed";
  }
  watch(() => account.value && account.value.logged_in && !account.value.login, (now, was) => { if (now && was === false) { fresh.value = true; void verify(); } });

  const known = computed(() => ({
    loggedIn: !!account.value?.logged_in && !(adoptTimedOut.value && account.value.login), login: !!account.value?.login, starting: starting.busy.value, urlFailed: !!starting.failure.value,
    sending: sending.busy.value, codeFailed: !!sending.failure.value, verifying: verifying.value, differs: !!account.value?.expected.differs,
  }));
  const phase = computed(() => providerPhase(known.value));
  const pill = computed(() => providerPill(phase.value, tongue.value, isKeyAccount(account.value) ? "neutral" : "bad"));
  const steps = computed(() => providerSteps(phase.value, starting.busy.value));

  /** To await in `<script setup>` of the page so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, account, unreadable, reload: refresh, phase, pill, steps, fresh, quota, measure, measuring, measureFailure, verify,
    found, adopt, adopting: adopting.busy, adoptFailure,
    login, starting: starting.busy, urlFailure: starting.failure, send, sending: sending.busy, codeFailure: sending.failure,
    logout, leaving: leaving.busy, logoutFailure: leaving.failure, expect, expecting: expecting.busy, expectFailure: expecting.failure,
    check, checking: checking.busy, checked, checkFailure: checking.failure };
}
