<script setup lang="ts">
// The instance's definition, its `debussy.toml` as the file says it now (else what runs, when it does not read): the fields a restart
// would change are marked. And the restart, which makes Debussy read it again, in two steps.
import type { Change, Instance } from "../../utils/instance";

const props = defineProps<{ running: Instance; defined: Instance | null; changes: readonly Change[]; problem: string; busy: boolean; restarting: boolean }>();
defineEmits<{ restart: [] }>();
const facts = computed(() => instanceDefinitionFacts(props.defined ?? props.running, props.changes));
const state = computed(() =>
  props.problem ? { tone: "bad" as const, text: "illisible" } : props.changes.length ? { tone: "active" as const, text: "modifiée" } : { tone: "ok" as const, text: "appliquée" });
</script>

<template>
  <section class="instance-panel" data-test="definition">
    <header class="instance-panel__head"><h2>Définition</h2><BasePill :tone="state.tone" outline data-test="definition-state">{{ state.text }}</BasePill></header>
    <dl class="facts">
      <template v-for="f in facts" :key="f.label">
        <dt>{{ f.label }}</dt>
        <dd :class="{ mono: f.mono }" :data-changed="f.changed || undefined">{{ f.value === "" ? "—" : f.value }}</dd>
      </template>
    </dl>
    <p class="instance-panel__hint">
      <template v-if="problem">Le fichier ne se lit pas : ce qui tourne est montré.</template>
      <template v-else-if="changes.length">Le fichier, tel qu'il est maintenant : un redémarrage applique ce qui est marqué.</template>
      <template v-else><code>debussy.toml</code>, tel que Debussy le fait tourner.</template>
    </p>
    <InstanceRestart :busy="busy" :restarting="restarting" @restart="$emit('restart')" />
  </section>
</template>
