<script setup lang="ts">
import type { Ceilings, Period } from "../../utils/sessions";

const props = defineProps<{ ceilings: Ceilings; busy: boolean; error: string }>();
defineEmits<{ set: [cap: number]; reset: []; budget: [usd: number, period: Period]; "no-budget": [] }>();
const amount = ref<string | number>(props.ceilings.budget_usd ?? "");
const period = ref<Period>(props.ceilings.period);
// Two sources, compared one by one: a poll that only changes `spent` leaves what the Director is typing alone.
watch([() => props.ceilings.budget_usd, () => props.ceilings.period], ([usd, p]) => { amount.value = usd ?? ""; period.value = p; });
const usd = computed(() => (String(amount.value).trim() === "" ? NaN : Number(amount.value)));
const valid = computed(() => usd.value >= props.ceilings.budget_min);
const label = useLabel();
const tongue = useTongue();
const source = computed(() => label(CAP_SOURCES[props.ceilings.cap_source]));
</script>

<template>
  <div class="sess-ceilings" data-test="ceilings">
    <div class="sess-ceilings__cap">
      <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" :aria-label="$t('session.ceilings.less')" :disabled="busy || ceilings.cap <= ceilings.cap_min" data-test="ceilings-less" @click="$emit('set', ceilings.cap - 1)" />
      <span class="num sess-ceilings__value" data-test="ceilings-cap">{{ ceilings.cap }}</span>
      <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" :aria-label="$t('session.ceilings.more')" :disabled="busy || ceilings.cap >= ceilings.cap_max" data-test="ceilings-more" @click="$emit('set', ceilings.cap + 1)" />
    </div>
    <p class="sess-ceilings__source" :title="ceilings.cap_source === 'env' ? $t('session.ceilings.envHint') : undefined" data-test="ceilings-source">{{ $t('session.ceilings.perTime', { source }) }}</p>
    <UButton v-if="ceilings.cap_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" :title="$t('session.ceilings.envHint')" data-test="ceilings-reset" @click="$emit('reset')">{{ $t('session.ceilings.reset') }}</UButton>
    <form class="sess-ceilings__budget" data-test="ceilings-budget-form" @submit.prevent="valid && $emit('budget', usd, period)">
      <label for="ceilings-budget">{{ $t('session.ceilings.budget') }}</label>
      <input id="ceilings-budget" v-model="amount" class="select" type="number" step="any" :min="ceilings.budget_min" placeholder="$" data-test="ceilings-budget">
      <select v-model="period" class="select" :aria-label="$t('session.ceilings.period')" data-test="ceilings-period">
        <option v-for="p in PERIODS" :key="p.id" :value="p.id">{{ tongue.label(p.label) }}</option>
      </select>
      <UButton type="submit" color="neutral" variant="outline" size="xs" :disabled="busy || !valid" data-test="ceilings-budget-set">{{ $t('session.ceilings.set') }}</UButton>
    </form>
    <UButton v-if="ceilings.budget_usd !== null" color="neutral" variant="link" size="xs" :disabled="busy" data-test="ceilings-no-budget" @click="$emit('no-budget')">{{ $t('session.ceilings.noBudget') }}</UButton>
    <BaseNotice v-if="error" tone="bad" data-test="ceilings-error">{{ error }}</BaseNotice>
  </div>
</template>
