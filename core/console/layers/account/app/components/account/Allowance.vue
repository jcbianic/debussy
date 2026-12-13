<script setup lang="ts">
// The allowance of a Mistral Vibe key on the Compte page, in the key's section: the month's gauge (its share, when it starts again, and
// whether going past it is billed by use), or why there is none (an API key pays by use: said alone, nothing to read; a key that may not see its usage); who read it
// and when, and « Relire », which asks Mistral and spends nothing. No pace and no target: the month has no length to follow. A month
// reached is said, not held: nothing here stops a session. Presenter: the page measures.
import type { AccountQuota } from "../../utils/account";

const props = defineProps<{ quota: AccountQuota | null; now: number; busy: boolean; failure: string; api?: boolean }>();
defineEmits<{ measure: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const PERMISSION = "see_org_inference_usage";   // the one Mistral's usage needs, said as Mistral names it
const shown = computed(() => allowanceOf(props.quota));
const closed = computed(() => (props.quota && shown.value === "windows" ? quotaClosed(props.quota, props.now, zone.value, tongue.value) : ""));   // said beside a window only
</script>

<template>
  <section v-if="api || shown === 'billed'" class="account-quota" data-test="account-allowance">
    <h3>{{ t("account.quota") }}</h3>
    <p class="account-quota__none" data-test="quota-api"><UIcon name="i-lucide-receipt-text" class="icon-m" /><span><b>{{ t("account.allowance.api") }}</b> {{ t("account.allowance.apiWhy") }}</span></p>
  </section>
  <section v-else class="account-quota" data-test="account-allowance">
    <h3>{{ t("account.quota") }}</h3>
    <ul v-if="quota && shown === 'windows'" class="account-quota__windows">
      <li v-for="w in quota.reading!.windows" :key="w.kind" class="account-quota__window" :data-test="`quota-${w.kind}`">
        <BaseGauge :value="w.reset ? 0 : w.used" :tone="accountTone(w.level)" :label="quotaPct(w)" :caption="quotaLabel(w, tongue)" />
        <p class="account-quota__resets">{{ quotaResets(w, now, zone, tongue) }}</p>
        <p v-if="quotaBeyond(w, tongue)" class="account-quota__beyond" data-test="quota-beyond">{{ quotaBeyond(w, tongue) }}</p>
      </li>
    </ul>
    <BaseNotice v-if="closed" tone="bad" icon="i-lucide-clock">{{ closed }}</BaseNotice>
    <template v-if="shown === 'denied'">
      <BaseNotice icon="i-lucide-eye-off" data-test="quota-denied">{{ t("account.allowance.denied") }}</BaseNotice>
      <i18n-t keypath="account.allowance.deniedHint" tag="p" class="account-hint" data-test="quota-denied-hint">
        <template #permission><code>{{ PERMISSION }}</code></template>
      </i18n-t>
    </template>
    <p v-else class="account-hint" data-test="quota-seen">{{ quota ? quotaSeen(quota, now, tongue) : t("account.quotaUnread") }}</p>
    <BaseNotice v-if="quota?.problem" tone="bad" icon="i-lucide-circle-alert">{{ t("account.allowance.failed", { problem: quota.problem }) }}</BaseNotice>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div>
      <UButton color="neutral" variant="outline" size="sm" icon="i-lucide-refresh-cw" :label="t('account.allowance.measure')" :loading="busy"
               :title="t('account.allowance.measureHint')" data-test="quota-measure" @click="$emit('measure')" />
    </div>
  </section>
</template>
