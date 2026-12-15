<script setup lang="ts">
// The header's card: the account's quota at a glance (each window's share, tinted by its level), and in its popover the account it
// is of, each window with a bar and when it starts again, the way to the consumption (the Observabilité page's tab) and the logout.
// A closed quota (ADR 0094, `quota.closed`) shows its reopening time in the pastille, and its popover opens with a block: « Quota atteint : rien ne démarre »,
// the cards in line (`queued`), when everything resumes by itself and « Relancer maintenant » (`relaunch`, a forced probe); what the last try found is `tried`
// (the quota answered: everything restarted, or it is still closed), and the popover closing says it was read (`settled`). Dimmed when the reading is stale; nothing before a first reading, and nothing for a provider the instance has not added (`providers`: none, no card). When Claude Code was seen logged in to another account than the one
// the instance expects, it says so, reading or not, and the popover leads to the Compte page. Mistral Vibe's month (`vibe`, the allowance of its key) follows Claude Code's windows after a thin rule, and is a group of its own in the popover
// (`AccountAllowancePop`); the dot takes the worst of both; an API key, a refused key, no key or no reading show no month in the pill. Presenter: the layout reads the account
// (when the popover opens: Claude Code is asked, never in the background) and logs out.
import type { Account, AccountPaceKind, AccountPaceMode, AccountProvider, AccountQuota, AccountTried } from "../../utils/account";

const props = withDefaults(defineProps<{ providers: AccountProvider[]; quota: AccountQuota | null; vibe?: AccountQuota | null; account: Account | null; leaving: boolean; failure: string; queued?: number; relaunching?: boolean; tried?: AccountTried | null; clock: () => number }>(), { vibe: null, queued: 0, relaunching: false, tried: null });
const emit = defineEmits<{ open: []; logout: []; pace: [mode: AccountPaceMode, kind: AccountPaceKind]; relaunch: []; settled: [] }>();
const open = ref(false);
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
watch(open, (o) => { if (o) emit("open"); else emit("settled"); });
const closed = computed(() => props.quota?.closed ?? null);
const hold = computed<ReturnType<typeof quotaHold> | null>((before) => keepSame(before, props.quota?.closed ? quotaHold(props.quota, props.queued, props.clock(), zone.value, tongue.value) : null));
const resumed = computed(() => (props.tried?.ok && !closed.value ? quotaResumed(props.tried.n, tongue.value) : null));
const refused = computed(() => {
  if (!closed.value || !props.tried || props.tried.ok) return "";
  const again = quotaReopening(closed.value.until, props.clock(), zone.value, tongue.value);
  return `${t("account.hold.refused", { at: quotaTriedAt(props.tried.at, zone.value) })}${again ? ` ${t("account.hold.refusedAgain", { at: again.at, in: again.in })}` : ""}`;
});
const target = computed(() => props.quota?.pacing?.mode === "target");
const kind = computed(() => (props.quota?.pacing?.kind as AccountPaceKind | undefined) ?? "seven_day");
const kinds = computed(() => PACE_KINDS.map((k) => ({ id: k.id, label: tongue.value.label(k.label) })));
const has = (harness: string) => props.providers.some((p) => p.harness === harness && p.added);   // a provider not added has no part in the card
const months = computed(() => (has("vibe") && props.vibe && allowanceOf(props.vibe) === "windows" ? props.vibe.reading!.windows : []));
const vibeSays = computed(() => has("vibe") && !!props.vibe && ["windows", "billed", "denied"].includes(allowanceOf(props.vibe)));
const claudeSays = computed(() => has("claude") && !!props.quota && !!(props.quota.reading?.windows.length || props.quota.expected.differs || target.value));
const tone = computed(() => quotaWorst(props.quota ? (closed.value ? "bad" : props.quota.level) : null, ...months.value.map((w) => (props.vibe?.closed ? "bad" : w.level))));
const who = computed(() => props.account?.email || props.quota?.expected.seen || "");
const title = computed(() => (props.quota ? accountExpectedSaid(props.quota.expected, tongue.value) || t("account.quotaOf", { seen: quotaSeen(props.quota, props.clock(), tongue.value) }) : t("account.quotaOf", { seen: quotaSeen(props.vibe!, props.clock(), tongue.value) })));
</script>

<template>
  <UPopover v-if="claudeSays || months.length" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="quota-card" :data-tone="tone" :data-stale="(quota ? !quota.fresh : !vibe?.fresh) || undefined"
            :title="title" data-test="quota-card">
      <UIcon name="i-lucide-gauge" class="icon-s" />
      <span class="quota-card__dot" aria-hidden="true" />
      <span v-for="w in quota?.reading?.windows" :key="w.kind" class="quota-card__value num" :data-tone="accountTone(w.level)">
        <small>{{ quotaShort(w, tongue) }}</small>{{ quotaPct(w) }}
      </span>
      <span v-for="w in months" :key="w.kind" class="quota-card__value quota-card__value--vibe num" :data-tone="accountTone(w.level)" :title="t('account.allowance.pill')" data-harness="vibe" data-test="quota-card-vibe">
        <small>{{ quotaShort(w, tongue) }}</small>{{ quotaPct(w) }}
      </span>
      <span v-if="closed" class="quota-card__until num" :title="t('account.hold.until')" data-test="quota-card-until">
        <UIcon name="i-lucide-clock" class="icon-s" />{{ hold?.at }}
      </span>
      <span v-if="quota?.expected.differs" class="quota-card__other" data-test="quota-card-other">
        <UIcon name="i-lucide-user-x" class="icon-s" /><span class="quota-card__other-text">{{ t("account.otherAccount") }}</span>
      </span>
    </button>
    <template #content>
      <div class="quota-pop" data-test="quota-pop">
        <section v-if="quota && has('claude')" class="quota-pop__harness" data-test="quota-pop-claude">
        <p v-if="vibeSays" class="quota-pop__name">{{ t("account.claudeCode") }}</p>
        <p class="quota-pop__who" data-test="quota-pop-who">
          <UIcon name="i-lucide-user-round" class="icon-s" />
          <span>{{ who || (account ? t("account.noAccount") : t("account.accountUnread")) }}</span>
          <BasePill v-if="account && !account.logged_in" tone="neutral">{{ t("account.loggedOut") }}</BasePill>
        </p>
        <p v-if="accountExpectedSaid(quota.expected, tongue)" class="quota-pop__other" data-test="quota-pop-other">{{ accountExpectedSaid(quota.expected, tongue) }}</p>
        <ul v-if="quota.reading?.windows.length" class="quota-pop__list">
          <li v-for="w in quota.reading.windows" :key="w.kind" class="quota-pop__row" :data-test="`quota-pop-${w.kind}`">
            <span class="quota-pop__label">{{ quotaLabel(w, tongue) }}</span>
            <svg class="quota-pop__bar" :data-tone="accountTone(w.level)" viewBox="0 0 100 6" preserveAspectRatio="none" aria-hidden="true">
              <rect class="quota-pop__track" width="100" height="6" rx="3" />
              <rect class="quota-pop__fill" :width="w.reset ? 0 : Math.min(100, Math.max(2, w.used * 100))" height="6" rx="3" />
              <line v-if="w.target != null" class="quota-pop__target" :x1="w.target * 100" :x2="w.target * 100" y1="0" y2="6" />
            </svg>
            <span class="quota-pop__pct num">{{ quotaPct(w) }}</span>
            <span class="quota-pop__detail">{{ quotaResets(w, clock(), zone, tongue) }}<template v-if="quotaPace(w, tongue)"> · {{ quotaPace(w, tongue) }}</template></span>
          </li>
        </ul>
        <div v-if="hold || resumed" class="quota-hold" :data-outcome="resumed ? 'ok' : undefined" data-test="quota-hold">
          <p v-if="resumed" class="quota-hold__said">
            <UIcon name="i-lucide-circle-check" class="icon-s" /><span><b>{{ resumed.title }}</b><span v-if="resumed.detail">{{ resumed.detail }}</span></span>
          </p>
          <template v-else-if="hold">
            <p class="quota-hold__said"><UIcon name="i-lucide-clock" class="icon-s" /><span><b>{{ hold.title }}</b><span>{{ hold.detail }}</span></span></p>
            <p v-if="refused" class="quota-hold__refused" data-test="quota-refused"><UIcon name="i-lucide-circle-alert" class="icon-s" /><span>{{ refused }}</span></p>
            <UButton color="primary" icon="i-lucide-refresh-cw" :label="relaunching ? t('account.hold.relaunching') : t('account.hold.relaunch')" :loading="relaunching" :disabled="relaunching" data-test="quota-relaunch" @click="emit('relaunch')" />
            <p class="quota-hold__hint">{{ t("account.hold.hint") }}</p>
          </template>
        </div>
        <div class="quota-pop__pace" data-test="quota-pace">
          <p class="quota-pop__pace-title">{{ t("account.pacing.mode") }}</p>
          <div class="quota-pop__choice" role="group" :aria-label="t('account.pacing.mode')">
            <button type="button" class="quota-pop__option" :aria-pressed="!target" data-test="quota-pace-burn" @click="emit('pace', 'burn', kind)">{{ t("account.pacing.burn") }}</button>
            <button type="button" class="quota-pop__option" :aria-pressed="target" data-test="quota-pace-target" @click="emit('pace', 'target', kind)">{{ t("account.pacing.target") }}</button>
          </div>
          <div v-if="target" class="quota-pop__choice" role="group" :aria-label="t('account.pacing.window')" data-test="quota-pace-window">
            <button v-for="k in kinds" :key="k.id" type="button" class="quota-pop__option" :aria-pressed="k.id === kind" :data-test="`quota-pace-kind-${k.id}`" @click="emit('pace', 'target', k.id)">{{ k.label }}</button>
          </div>
          <p v-if="pacingState(quota, tongue)" class="quota-pop__pace-state" :data-held="!!quota.pacing?.held || undefined" data-test="quota-pace-state">{{ pacingState(quota, tongue) }}</p>
          <p class="quota-pop__seen" data-test="quota-pace-outside">{{ t("account.pacing.outside") }}</p>
        </div>
        <p class="quota-pop__seen">{{ quotaSeen(quota, clock(), tongue) }}</p>
        </section>
        <AccountAllowancePop v-if="vibe && vibeSays" :quota="vibe" :now="clock()" @leave="open = false" />
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
        <div class="quota-pop__actions">
          <NuxtLink to="/observability/quota" class="quota-pop__link" data-test="quota-pop-link" @click="open = false">
            {{ t("account.seeUsage") }} <UIcon name="i-lucide-arrow-right" class="icon-s" />
          </NuxtLink>
          <NuxtLink v-if="quota?.expected.differs" to="/account" class="quota-pop__link" data-test="quota-pop-account" @click="open = false">
            {{ t("account.seeAccount") }} <UIcon name="i-lucide-arrow-right" class="icon-s" />
          </NuxtLink>
          <AccountLogout v-if="account?.logged_in" :busy="leaving" :label="t('account.logOutClaude')" @logout="emit('logout')" />
        </div>
      </div>
    </template>
  </UPopover>
</template>
