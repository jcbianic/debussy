<script setup lang="ts">
// The seven steps of the setup, drawn: a strip of icons on the Home, a list with the proof of each done step on the Instance page. The next
// step is set apart (`data-state`), the done ones tick. A presenter: the domain says which is done and which is next.
import type { SetupRow } from "../../utils/setup";

defineProps<{ rows: readonly SetupRow[]; mode: "home" | "instance" }>();
</script>

<template>
  <ol v-if="mode === 'home'" class="setup-strip" data-test="setup-steps" data-mode="home">
    <li v-for="r in rows" :key="r.id" :data-state="r.state" :title="`${r.n}. ${r.label}`" :data-test="`setup-step-${r.id}`">
      <span class="setup-dot"><UIcon :name="r.icon" class="icon" /><span class="setup-dot__n">{{ r.n }}</span></span>
      <span class="setup-strip__label">{{ r.short }}</span>
    </li>
  </ol>
  <ol v-else class="setup-list" data-test="setup-steps" data-mode="instance">
    <li v-for="r in rows" :key="r.id" :data-state="r.state" :data-test="`setup-step-${r.id}`">
      <span class="setup-dot"><UIcon :name="r.icon" class="icon" /><span class="setup-dot__n">{{ r.n }}</span></span>
      <span>
        <span class="setup-list__label">{{ r.label }}</span>
        <span v-if="r.proof" class="setup-list__proof" :data-test="`setup-proof-${r.id}`">{{ r.proof }}</span>
      </span>
    </li>
  </ol>
</template>
