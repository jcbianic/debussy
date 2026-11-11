<script setup lang="ts">
// The gateway's load: sessions running against the cap, messages waiting, pause, and the budget spent over its ceiling.
import type { Capacity } from "../../utils/sessions";

defineProps<{ capacity: Capacity }>();
</script>

<template>
  <BaseMeta data-test="capacity">
    <span>{{ capacity.running }}/{{ capacity.cap }} en cours</span>
    <span>{{ capacity.waiting }} message(s) en attente</span>
    <BasePill v-if="capacity.paused" tone="warn" outline>PAUSE</BasePill>
    <span v-if="capacity.budget_usd !== null" data-test="capacity-budget">
      budget {{ usd(capacity.spent) }} / {{ usd(capacity.budget_usd) }} ({{ periodLabel(capacity.period) }})
    </span>
    <span v-if="capacity.budget_usd !== null" data-test="capacity-budget-note">dépensé = runs terminés</span>
    <BasePill v-if="capacity.budget_held" tone="warn" outline data-test="capacity-budget-held">BUDGET ATTEINT</BasePill>
  </BaseMeta>
</template>
