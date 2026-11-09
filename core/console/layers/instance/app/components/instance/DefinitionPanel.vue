<script setup lang="ts">
// The instance's definition, its `debussy.toml` as the file says it now (else what runs, when it does not read): the fields a restart
// would change are marked. Its icon, changed from here (an image picked, emitted as `icon`; `sending` while it goes); and the restart,
// which makes Debussy read the file again, in two steps.
import type { Change, Instance } from "../../utils/instance";

const props = defineProps<{
  running: Instance; defined: Instance | null; changes: readonly Change[]; problem: string; busy: boolean; restarting: boolean; sending: boolean;
}>();
const emit = defineEmits<{ restart: []; icon: [image: File] }>();
const picker = useTemplateRef<HTMLInputElement>("picker");
function picked() {
  const image = picker.value?.files?.[0];
  if (image) emit("icon", image);
  if (picker.value) picker.value.value = "";   // the same image may be picked again
}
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
    <div class="instance-panel__acts">
      <input ref="picker" type="file" accept="image/png,image/jpeg,image/gif,image/webp,image/x-icon,image/svg+xml" hidden data-test="instance-icon-file" @change="picked">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-image-up" label="Changer l'icône" :loading="sending" :disabled="!!problem"
               data-test="instance-icon-change" @click="picker?.click()" />
      <InstanceRestart :busy="busy" :restarting="restarting" @restart="$emit('restart')" />
    </div>
  </section>
</template>
