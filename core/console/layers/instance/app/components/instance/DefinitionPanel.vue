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
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => instanceDefinitionFacts(props.defined ?? props.running, props.changes, tongue.value));
const state = computed(() =>
  props.problem ? { tone: "bad" as const, text: t("instance.definition.unreadable") } : props.changes.length ? { tone: "active" as const, text: t("instance.definition.changed") } : { tone: "ok" as const, text: t("instance.definition.applied") });
</script>

<template>
  <section class="instance-panel" data-test="definition">
    <header class="instance-panel__head"><h2>{{ t("instance.definition.title") }}</h2><BasePill :tone="state.tone" outline data-test="definition-state">{{ state.text }}</BasePill></header>
    <dl class="facts">
      <template v-for="f in facts" :key="f.label">
        <dt>{{ f.label }}</dt>
        <dd :class="{ mono: f.mono }" :data-changed="f.changed || undefined" :data-mark="f.changed ? t('instance.definition.marked') : undefined">{{ f.value === "" ? "—" : f.value }}</dd>
      </template>
    </dl>
    <p class="instance-panel__hint">
      <template v-if="problem">{{ t("instance.definition.hintProblem") }}</template>
      <template v-else-if="changes.length">{{ t("instance.definition.hintChanges") }}</template>
      <i18n-t v-else keypath="instance.definition.hintSame" tag="span"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t>
    </p>
    <div class="instance-panel__acts">
      <input ref="picker" type="file" accept="image/png,image/jpeg,image/gif,image/webp,image/x-icon,image/svg+xml" hidden data-test="instance-icon-file" @change="picked">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-image-up" :label="t('instance.definition.icon')" :loading="sending" :disabled="!!problem"
               data-test="instance-icon-change" @click="picker?.click()" />
      <InstanceRestart :busy="busy" :restarting="restarting" @restart="$emit('restart')" />
    </div>
  </section>
</template>
