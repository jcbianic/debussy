<script setup lang="ts">
import type { QueueCeilings, SetQueueCeilings } from "../../utils/queue";

const { t } = useI18n();
const tongue = useTongue();
const props = defineProps<{ ceilings: QueueCeilings | null; busy: boolean; failure: string }>();
const emit = defineEmits<{ set: [body: SetQueueCeilings]; reset: [names: string[]] }>();
const minutes = ref("");
watch(() => props.ceilings?.timeout_s, (s) => { if (s) minutes.value = String(queueMinutes(s)); }, { immediate: true });
const bounds = computed(() => (props.ceilings ? { min: Math.ceil(props.ceilings.timeout_min / 60), max: Math.floor(props.ceilings.timeout_max / 60) } : { min: 1, max: 1440 }));
const askable = computed(() => {
  const n = Number(minutes.value);
  return Number.isInteger(n) && n >= bounds.value.min && n <= bounds.value.max && n * 60 !== props.ceilings?.timeout_s;
});
const gio = ref("");
// two decimals are typed: the field untouched is the ceiling already there, whatever its rounding dropped
const kept = computed(() => (props.ceilings ? String(Math.round((props.ceilings.mem_mib / 1024) * 100) / 100) : ""));
watch(kept, (g) => { gio.value = g; }, { immediate: true });
const memMib = computed(() => (String(gio.value).trim() === "" ? NaN : Math.round(Number(gio.value) * 1024)));
const memAskable = computed(() => {
  const c = props.ceilings;
  const n = memMib.value;
  return !!c && Number.isInteger(n) && (n === 0 || (n >= c.mem_min_mib && n <= c.mem_max_mib)) && n !== c.mem_mib && String(gio.value) !== kept.value;
});
const hold = computed(() => (props.ceilings?.hold_at ?? "bad") as "bad" | "warn" | "never");   // `never`, which the environment alone says, presses neither
const HOLDS = computed(() => [{ id: "bad", label: t("queue.holdBad"), hint: t("queue.holdBadHint") }, { id: "warn", label: t("queue.holdWarn"), hint: t("queue.holdWarnHint") }] as const);
</script>

<template>
  <BaseFold name="queue-rail-settings" :title="t('queue.settings')" icon="i-lucide-sliders-horizontal">
    <p v-if="!ceilings" class="rail-note" data-test="queue-ceilings-none">{{ t("queue.settingsNone") }}</p>
    <template v-else>
      <div class="queue-set">
        <p class="queue-set__label">{{ t("queue.cap") }}</p>
        <div class="queue-set__row">
          <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" :aria-label="t('queue.capLess')" :disabled="busy || ceilings.cap <= ceilings.cap_min" data-test="queue-cap-less" @click="emit('set', { cap: ceilings.cap - 1 })" />
          <span class="num queue-set__value" data-test="queue-cap">{{ ceilings.cap }}</span>
          <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" :aria-label="t('queue.capMore')" :disabled="busy || ceilings.cap >= ceilings.cap_max" data-test="queue-cap-more" @click="emit('set', { cap: ceilings.cap + 1 })" />
        </div>
        <p class="queue-set__source" data-test="queue-cap-source">{{ queueSourceWords(ceilings.cap_source, tongue) }}</p>
        <UButton v-if="ceilings.cap_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-cap-reset" @click="emit('reset', ['cap'])">{{ t("queue.resetEnv") }}</UButton>
      </div>

      <div class="queue-set">
        <p class="queue-set__label">{{ t("queue.timeout") }}</p>
        <div class="queue-set__row">
          <UInput v-model="minutes" type="number" size="sm" class="queue-set__minutes" :min="bounds.min" :max="bounds.max" :aria-label="t('queue.timeout')" data-test="queue-timeout" />
          <UButton color="neutral" size="xs" :label="t('queue.apply')" :disabled="busy || !askable" data-test="queue-timeout-apply" @click="emit('set', { timeout_s: Number(minutes) * 60 })" />
        </div>
        <p class="queue-set__source" data-test="queue-timeout-source">{{ t("queue.timeoutBounds", { min: bounds.min, max: bounds.max }) }} · {{ queueSourceWords(ceilings.timeout_source, tongue) }}</p>
        <UButton v-if="ceilings.timeout_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-timeout-reset" @click="emit('reset', ['timeout'])">{{ t("queue.resetEnv") }}</UButton>
      </div>

      <div class="queue-set">
        <p class="queue-set__label">{{ t("queue.mem") }}</p>
        <div class="queue-set__row">
          <UInput v-model="gio" type="number" step="any" size="sm" class="queue-set__minutes" min="0" :max="ceilings.mem_max_mib / 1024" :aria-label="t('queue.mem')" data-test="queue-mem" />
          <UButton color="neutral" size="xs" :label="t('queue.apply')" :disabled="busy || !memAskable" data-test="queue-mem-apply" @click="emit('set', { mem_mib: memMib })" />
        </div>
        <p class="queue-set__source" data-test="queue-mem-source">{{ t("queue.memBounds", { min: queueGio(ceilings.mem_min_mib, tongue), max: queueGio(ceilings.mem_max_mib, tongue) }) }} </p>
        <p class="queue-set__source" data-test="queue-mem-now">{{ queueMemWords(ceilings, tongue) }}</p>
        <UButton v-if="ceilings.mem_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-mem-reset" @click="emit('reset', ['mem'])">{{ t("queue.resetEnv") }}</UButton>
      </div>

      <div class="queue-set">
        <p class="queue-set__label">{{ t("queue.hold") }}</p>
        <BaseSegmented :model-value="hold" :options="HOLDS" :label="t('queue.holdLevel')" data-test="queue-hold" @update:model-value="(v) => emit('set', { hold_at: v })" />
        <p class="queue-set__source" data-test="queue-hold-source">{{ queueSourceWords(ceilings.hold_at_source, tongue) }}</p>
        <UButton v-if="ceilings.hold_at_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="queue-hold-reset" @click="emit('reset', ['hold_at'])">{{ t("queue.resetEnv") }}</UButton>
      </div>
      <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="queue-ceilings-failure">{{ failure }}</BaseNotice>
    </template>
  </BaseFold>
</template>
