<script setup lang="ts">
// The header's card: the account's quota at a glance (each window's share, tinted by its level), and in its popover the account it
// is of, each window with a bar and when it starts again, the way to the consumption (the Observabilité page's tab) and the logout.
// Dimmed when the reading is stale; nothing before a first reading. When Claude Code was seen logged in to another account than the one
// the instance expects, it says so, reading or not, and the popover leads to the Compte page. Presenter: the layout reads the account
// (when the popover opens: Claude Code is asked, never in the background) and logs out.
import type { Account, AccountPaceKind, AccountPaceMode, AccountQuota } from "../../utils/account";

const props = defineProps<{ quota: AccountQuota | null; account: Account | null; leaving: boolean; failure: string }>();
const emit = defineEmits<{ open: []; logout: []; pace: [mode: AccountPaceMode, kind: AccountPaceKind] }>();
const open = ref(false);
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
watch(open, (o) => { if (o) emit("open"); });
const target = computed(() => props.quota?.pacing?.mode === "target");
const kind = computed(() => (props.quota?.pacing?.kind as AccountPaceKind | undefined) ?? "seven_day");
const kinds = computed(() => PACE_KINDS.map((k) => ({ id: k.id, label: tongue.value.label(k.label) })));
const who = computed(() => props.account?.email || props.quota?.expected.seen || "");
</script>

<template>
  <UPopover v-if="quota && (quota.reading?.windows.length || quota.expected.differs || target)" v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <button type="button" class="quota-card" :data-tone="accountTone(quota.level)" :data-stale="!quota.fresh || undefined"
            :title="accountExpectedSaid(quota.expected, tongue) || t('account.quotaOf', { seen: quotaSeen(quota, undefined, tongue) })" data-test="quota-card">
      <UIcon name="i-lucide-gauge" class="icon-s" />
      <span class="quota-card__dot" aria-hidden="true" />
      <span v-for="w in quota.reading?.windows" :key="w.kind" class="quota-card__value num" :data-tone="accountTone(w.level)">
        <small>{{ quotaShort(w, tongue) }}</small>{{ quotaPct(w) }}
      </span>
      <span v-if="quota.expected.differs" class="quota-card__other" data-test="quota-card-other">
        <UIcon name="i-lucide-user-x" class="icon-s" /><span class="quota-card__other-text">{{ t("account.otherAccount") }}</span>
      </span>
    </button>
    <template #content>
      <div class="quota-pop" data-test="quota-pop">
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
            <span class="quota-pop__detail">{{ quotaResets(w, Date.now(), zone, tongue) }}<template v-if="quotaPace(w, tongue)"> · {{ quotaPace(w, tongue) }}</template></span>
          </li>
        </ul>
        <div class="quota-pop__pace" data-test="quota-pace">
          <p class="quota-pop__pace-title">{{ t("account.pacing.mode") }}</p>
          <div class="quota-pop__choice" role="group" :aria-label="t('account.pacing.mode')">
            <button type="button" class="quota-pop__option" :aria-pressed="!target" data-test="quota-pace-burn" @click="emit('pace', 'burn', kind)">{{ t("account.pacing.burn") }}</button>
            <button type="button" class="quota-pop__option" :aria-pressed="target" data-test="quota-pace-target" @click="emit('pace', 'target', kind)">{{ t("account.pacing.target") }}</button>
          </div>
          <div v-if="target" class="quota-pop__choice" role="group" :aria-label="t('account.pacing.window')" data-test="quota-pace-window">
            <button v-for="k in kinds" :key="k.id" type="button" class="quota-pop__option" :aria-pressed="k.id === kind" :data-test="`quota-pace-kind-${k.id}`" @click="emit('pace', 'target', k.id)">{{ k.label }}</button>
          </div>
          <p v-if="pacingState(quota, tongue)" class="quota-pop__pace-state" :data-held="!!quota.pacing.held || undefined" data-test="quota-pace-state">{{ pacingState(quota, tongue) }}</p>
          <p class="quota-pop__seen" data-test="quota-pace-outside">{{ t("account.pacing.outside") }}</p>
        </div>
        <p class="quota-pop__seen">{{ quotaSeen(quota, undefined, tongue) }}</p>
        <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
        <div class="quota-pop__actions">
          <NuxtLink to="/observability/quota" class="quota-pop__link" data-test="quota-pop-link" @click="open = false">
            {{ t("account.seeUsage") }} <UIcon name="i-lucide-arrow-right" class="icon-s" />
          </NuxtLink>
          <NuxtLink v-if="quota.expected.differs" to="/account" class="quota-pop__link" data-test="quota-pop-account" @click="open = false">
            {{ t("account.seeAccount") }} <UIcon name="i-lucide-arrow-right" class="icon-s" />
          </NuxtLink>
          <AccountLogout v-if="account?.logged_in" :busy="leaving" @logout="emit('logout')" />
        </div>
      </div>
    </template>
  </UPopover>
</template>
