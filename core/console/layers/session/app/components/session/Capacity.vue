<script setup lang="ts">
// The gateway's load: sessions running against the cap, messages waiting, pause, and the budget spent over its ceiling.
import type { Capacity } from "../../utils/sessions";

defineProps<{ capacity: Capacity }>();
const tongue = useTongue();
</script>

<template>
  <BaseMeta data-test="capacity">
    <span>{{ $t('session.capacity.running', { running: capacity.running, cap: capacity.cap }) }}</span>
    <span>{{ $t('session.capacity.waiting', { n: capacity.waiting }) }}</span>
    <BasePill v-if="capacity.paused" tone="warn" outline>{{ $t('session.capacity.paused') }}</BasePill>
    <span v-if="capacity.budget_usd !== null" data-test="capacity-budget">
      {{ $t('session.capacity.budget', { spent: usd(capacity.spent), budget: usd(capacity.budget_usd), period: periodLabel(capacity.period, tongue) }) }}
    </span>
    <span v-if="capacity.budget_usd !== null" data-test="capacity-budget-note">{{ $t('session.capacity.budgetNote') }}</span>
    <BasePill v-if="capacity.budget_held" tone="warn" outline data-test="capacity-budget-held">{{ $t('session.capacity.budgetHeld') }}</BasePill>
  </BaseMeta>
</template>
