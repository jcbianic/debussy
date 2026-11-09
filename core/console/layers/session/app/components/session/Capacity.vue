<script setup lang="ts">
// The gateway's load: sessions running against the cap, messages waiting, pause.
import type { Capacity } from "../../utils/sessions";

defineProps<{ capacity: Capacity }>();
</script>

<template>
  <BaseMeta data-test="capacity">
    <span>{{ capacity.running }}/{{ capacity.cap }} en cours</span>
    <span>{{ capacity.waiting }} message(s) en attente</span>
    <BasePill v-if="capacity.paused" tone="warn" outline>PAUSE</BasePill>
  </BaseMeta>
</template>
