<script setup lang="ts">
// The ceilings on the runs at once, in the Sessions' rail: the cap, how many sessions may run together on this machine, where it comes
// from, a minus and a plus that set it one at a time within the bounds the view gives, and, when the Director set it here, a way back to
// the environment's. Under it, the budget: dollars over a period (24 h, 7 j, 30 j), set or lifted (« Sans budget »). Presenter: it emits
// what is asked; the page sets it (useSessionCeilings).
import type { Ceilings, Period } from "../../utils/sessions";

const props = defineProps<{ ceilings: Ceilings; busy: boolean; error: string }>();
defineEmits<{ set: [cap: number]; reset: []; budget: [usd: number, period: Period]; "no-budget": [] }>();
const amount = ref<string | number>(props.ceilings.budget_usd ?? "");
const period = ref<Period>(props.ceilings.period);
// Two sources, compared one by one: a poll that only changes `spent` leaves what the Director is typing alone.
watch([() => props.ceilings.budget_usd, () => props.ceilings.period], ([usd, p]) => { amount.value = usd ?? ""; period.value = p; });
const usd = computed(() => (String(amount.value).trim() === "" ? NaN : Number(amount.value)));
const valid = computed(() => usd.value >= props.ceilings.budget_min);
const SOURCES = { ledger: "réglé ici", env: "valeur de l'environnement", default: "valeur par défaut" } as const;
const source = computed(() => SOURCES[props.ceilings.cap_source]);
</script>

<template>
  <div class="sess-ceilings" data-test="ceilings">
    <div class="sess-ceilings__cap">
      <UButton icon="i-lucide-minus" color="neutral" variant="outline" size="xs" aria-label="Une session de moins à la fois" :disabled="busy || ceilings.cap <= ceilings.cap_min" data-test="ceilings-less" @click="$emit('set', ceilings.cap - 1)" />
      <span class="num sess-ceilings__value" data-test="ceilings-cap">{{ ceilings.cap }}</span>
      <UButton icon="i-lucide-plus" color="neutral" variant="outline" size="xs" aria-label="Une session de plus à la fois" :disabled="busy || ceilings.cap >= ceilings.cap_max" data-test="ceilings-more" @click="$emit('set', ceilings.cap + 1)" />
    </div>
    <p class="sess-ceilings__source" data-test="ceilings-source">sessions à la fois · {{ source }}</p>
    <UButton v-if="ceilings.cap_source === 'ledger'" color="neutral" variant="link" size="xs" :disabled="busy" data-test="ceilings-reset" @click="$emit('reset')">Remettre la valeur de l'environnement</UButton>
    <form class="sess-ceilings__budget" data-test="ceilings-budget-form" @submit.prevent="valid && $emit('budget', usd, period)">
      <label for="ceilings-budget">Budget</label>
      <input id="ceilings-budget" v-model="amount" class="select" type="number" step="any" :min="ceilings.budget_min" placeholder="$" data-test="ceilings-budget">
      <select v-model="period" class="select" aria-label="Période du budget" data-test="ceilings-period">
        <option v-for="p in PERIODS" :key="p.id" :value="p.id">{{ p.label }}</option>
      </select>
      <UButton type="submit" color="neutral" variant="outline" size="xs" :disabled="busy || !valid" data-test="ceilings-budget-set">Fixer</UButton>
    </form>
    <UButton v-if="ceilings.budget_usd !== null" color="neutral" variant="link" size="xs" :disabled="busy" data-test="ceilings-no-budget" @click="$emit('no-budget')">Sans budget</UButton>
    <BaseNotice v-if="error" tone="bad" data-test="ceilings-error">{{ error }}</BaseNotice>
  </div>
</template>
