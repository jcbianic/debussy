// `look` asks the probe to read a quota that is not fresh (at most once per 30 min, the gateway decides)
import type { AccountPaceKind, AccountPaceMode, AccountTried } from "../utils/account";

// `read`: the gateway answered, or failed to; until then a quota that is null is not one that cannot be read.
// `relaunch(n)` forces the probe on a closed quota (ADR 0094); `tried` says whether the quota answered or is still closed; `refusedAt` is when it found it still closed, "" otherwise
export function useAccountQuota(o: { look?: boolean; queued?: Readonly<Ref<number>>; harness?: "claude" | "vibe" } = {}) {
  const api = useAccountApi();
  const harness = o.harness === "claude" ? "" : o.harness ?? "";
  const { data, ready, refresh } = usePolledRead(harness ? `account-quota-${harness}` : "account-quota", () => api.quota(harness).catch(() => null), { ms: 60_000 });
  const quota = computed({ get: () => data.value ?? null, set: (q) => { data.value = q; } });
  const read = computed(() => data.value !== undefined);
  if (o.look) onMounted(() => { ready.then(async () => { if (!quota.value?.fresh) quota.value = await api.probe(false, harness); }).catch(() => {}); });

  const act = useAct();
  const measure = () => act.run(async () => { quota.value = await api.probe(true, harness); });
  const tried = ref<AccountTried | null>(null);
  const relaunch = (n = 0) => act.run(async () => {
    const q = await api.probe(true);
    quota.value = q;
    tried.value = { at: q.probed_at ?? new Date().toISOString(), ok: !q.closed, n };
  });
  const refusedAt = computed(() => (quota.value?.closed && tried.value && !tried.value.ok ? tried.value.at : ""));
  const dismiss = () => { if (tried.value?.ok) tried.value = null; };
  const { said } = useNotify();
  const { t } = useI18n();
  const { hour } = useFormat();
  let waiting = 0;
  const queued = o.queued;
  if (queued) watch(() => quota.value?.closed ?? null, (now, was) => {
    if (now) waiting = queued.value;
    if (!now && was && !tried.value?.ok) said(t("account.hold.reopenedTitle", { at: hour(was.until || new Date().toISOString()) }), { why: waiting > 0 ? t("account.hold.reopenedCards", { n: waiting }) : undefined });
  });
  if (queued) watch(queued, (n) => { if (quota.value?.closed && n > 0) waiting = n; });
  const pace = (mode: AccountPaceMode, kind: AccountPaceKind) => act.run(async () => { quota.value = await api.pace(mode, kind); });
  return { quota, read, reload: refresh, measure, measuring: act.busy, measureFailure: act.failure, pace, relaunch, tried, refusedAt, dismiss };
}
