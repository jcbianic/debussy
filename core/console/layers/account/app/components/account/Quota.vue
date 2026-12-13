<script setup lang="ts">
// The account's quota on the Compte page: a gauge per window (its share, when it starts again), who read it and when, and a way to
// have the probe read it now (a tiny run of Claude Code: it spends a little of the quota). Presenter: the page measures.
import type { AccountQuota, AccountQuotaWindow } from "../../utils/account";

defineProps<{ quota: AccountQuota | null; busy: boolean; failure: string; now: number }>();
defineEmits<{ measure: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
</script>

<template>
  <section class="account-quota" data-test="account-quota">
    <h2>{{ t("account.quota") }}</h2>
    <ul v-if="busy && !quota?.reading" class="account-quota__windows">
      <li v-for="kind in ['five_hour', 'seven_day']" :key="kind" class="account-quota__window" data-test="quota-placeholder">
        <BaseGauge :value="0" tone="neutral" label="…" :caption="quotaLabel({ kind } as AccountQuotaWindow, tongue)" />
      </li>
    </ul>
    <ul v-else-if="quota?.reading?.windows.length" class="account-quota__windows">
      <li v-for="w in quota.reading.windows" :key="w.kind" class="account-quota__window" :data-test="`quota-${w.kind}`">
        <BaseGauge :value="w.reset ? 0 : w.used" :tone="accountTone(w.level)" :mark="w.reset ? null : w.target" :label="quotaPct(w)" :caption="quotaLabel(w, tongue)" />
        <p class="account-quota__resets">{{ quotaResets(w, now, zone, tongue) }}</p>
        <p v-if="quotaPace(w, tongue)" class="account-quota__pace" :data-pace="w.pace" :data-test="`quota-pace-${w.kind}`">{{ quotaPace(w, tongue) }}</p>
      </li>
    </ul>
    <section v-if="quota?.pacing" class="account-quota__pacing" data-test="quota-pacing">
      <dl>
      <dt>{{ t("account.pacing.mode") }}</dt>
      <dd>{{ quota.pacing.mode === "target" ? t("account.pacing.target") : t("account.pacing.burn") }}</dd>
      <template v-if="quota.pacing.mode === 'target'">
        <dt>{{ t("account.pacing.window") }}</dt>
        <dd>{{ pacingFollowed(quota, tongue) }}</dd>
      </template>
      </dl>
      <p v-if="pacingState(quota, tongue)" class="account-quota__pacing-state" :data-held="!!quota.pacing.held || undefined">{{ pacingState(quota, tongue) }}</p>
      <p class="account-hint">{{ t("account.pacing.outside") }}</p>
    </section>
    <p v-if="busy && !quota?.reading" class="account-hint" role="status" data-test="quota-reading">{{ t("account.reading") }}</p>
    <p v-else class="account-hint" data-test="quota-seen">{{ quota ? quotaSeen(quota, now, tongue) : t("account.quotaUnread") }}</p>
    <BaseNotice v-if="quota?.problem && !busy" tone="bad" icon="i-lucide-circle-alert">{{ t("account.probeFailed", { problem: quota.problem }) }}</BaseNotice>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div>
      <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-refresh-cw" :label="t('account.measure')" :loading="busy"
               :title="t('account.measureHint')" data-test="quota-measure" @click="$emit('measure')" />
    </div>
  </section>
</template>
