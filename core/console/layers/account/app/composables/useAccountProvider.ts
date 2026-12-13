// One provider's section on the Compte page (card 463, T2a): its account, read once under a key the header shares (the layout reads the same
// one), each act answering with the account as it now is, its login in steps, and the check that follows a connection: the quota's forced
// probe (T1), whose answer says whether the connection is proved; for a key (Mistral Vibe's, T2b) the month read at Mistral. Takes the harness
// and nothing else; the quota's key, the header's, is shared.
import { isApiKey, isKeyAccount, providerIdentity, providerPhase, providerPill, providerSteps } from "../utils/accountProvider";
import type { Account, AccountCheck, AccountKey } from "../utils/account";

const ADOPT_EVERY = 3_000, ADOPT_MS = 120_000;   // the account read again every 3 s, for 2 min at most, while the tab is shown

export function useAccountProvider(harness: string) {
  const tongue = useTongue();
  const { t } = useI18n();
  const api = useAccountApi();
  const asyncData = useRead(providerIdentity(harness).read, () => api.show(harness));   // Claude Code's key is the header's: its popover reads the same account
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
  // What this machine already has, read when the section is not connected (on demand: nothing is kept), and used on a click. Claude Code's own
  // sign-in is then waited for: the account is read again every 3 s, 2 min at most, until it is logged in.
  const found = ref<Account | AccountKey | null>(null);
  onMounted(() => { if (!account.value?.logged_in) api.found(harness).then((f) => { found.value = f; }, () => { found.value = null; }); });
  const adopting = useAct();
  const adoptTimedOut = ref(false);
  // The wait for the sign-in is a poll of the polling clock (utils/polling.ts): one read is a process of the CLI, so it is made only while the
  // tab is shown, outside the ledger (nothing tells the console that the machine's browser concluded), and for 2 min at most.
  const waiting = ref(false);
  let ended: (() => void) | undefined, waited = 0;
  const stopWaiting = () => { waiting.value = false; ended?.(); ended = undefined; };
  usePolling(async () => {
    account.value = await api.show(harness);
    waited += ADOPT_EVERY;
    if (account.value.logged_in || waited >= ADOPT_MS) stopWaiting();
  }, { ms: ADOPT_EVERY, key: `account-adopt:${harness}`, outside: true, during: () => waiting.value });
  onScopeDispose(stopWaiting);
  const adopt = () => adopting.run(async () => {
    sending.failure.value = ""; adoptTimedOut.value = false;
    account.value = await api.adopt(harness);
    if (!account.value.logged_in) {
      waited = 0;
      await new Promise<void>((done) => { ended = done; waiting.value = true; });
    }
    adoptTimedOut.value = !account.value.logged_in;
  });
  const adoptFailure = computed(() => adopting.failure.value || (adoptTimedOut.value ? t("account.found.timeout") : ""));
  const checking = useAct();
  const checked = ref<AccountCheck | null>(null);
  const check = () => checking.run(async () => { checked.value = await api.check(harness); });

  // The connection is proved by the probe, forced: the page asks it once the account turns logged in (not at the first read), and « Vérifier »
  // under step 3 asks it again. A probe that fails leaves the account connected and not verified.
  const verifying = ref<"idle" | "running" | "failed">("idle");
  const fresh = ref(false);   // « Connecté à l'instant »: until the next act of the section
  async function verify() {
    if (isApiKey(account.value)) return;   // an API key has no quota to read: « Vérifier » (`check`) is its only check
    verifying.value = "running";
    const ok = await measure();
    verifying.value = ok && !quota.value?.problem ? "idle" : "failed";
  }
  watch(() => account.value?.logged_in, (now, was) => { if (now && was === false) { fresh.value = true; void verify(); } });

  const known = computed(() => ({
    loggedIn: !!account.value?.logged_in, login: !!account.value?.login, starting: starting.busy.value, urlFailed: !!starting.failure.value,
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
