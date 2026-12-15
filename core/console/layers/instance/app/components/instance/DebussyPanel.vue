<script setup lang="ts">
// Debussy, the engine that runs the instance: the track of versions (the running one, those above), what the last check says and
// when, how the last restart went, and the acts (InstanceUpdateActs): check now, update.
import type { Phase, UpdateCheck } from "../../utils/instance";

const props = defineProps<{
  update: UpdateCheck | null; checking: boolean; checkError: string; phase: Phase | null; clock: () => number;
  updatable: boolean; applying: boolean; updating: boolean; applyError: string; versions?: readonly string[];
}>();
defineEmits<{ check: []; apply: [version?: string] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const verdict = computed(() => (props.update ? updateVerdict(props.update, tongue.value) : null));
const lastLine = computed<ReturnType<typeof instanceLastRestart>>((before) => keepSame(before, instanceLastRestart(props.phase, (iso) => ago(iso, props.clock()), tongue.value)));   // from the page's clock, drawn again when it changes
const checked = computed(() => (props.update ? t("instance.debussy.checked", { ago: ago(props.update.checked_at, props.clock()) }) : ""));
</script>

<template>
  <section class="instance-panel" data-test="updates">
    <header class="instance-panel__head">
      <h2>{{ ENGINE_NAME }}</h2>
      <BasePill v-if="verdict" :tone="verdict.tone" outline>{{ update?.behind.length ? t("instance.debussy.late") : t("instance.debussy.current") }}</BasePill>
    </header>
    <ol v-if="update" class="instance-track" :aria-label="t('instance.versions')">
      <li v-for="s in instanceVersionTrack(update)" :key="s.label" :data-at="s.at"><span class="instance-track__dot" />{{ s.label }}</li>
    </ol>
    <BaseNotice v-if="checkError" tone="bad" icon="i-lucide-unplug">{{ checkError }}</BaseNotice>
    <p v-if="verdict" class="instance-panel__text" data-test="verdict">{{ verdict.text }}</p>
    <p v-if="update" class="instance-panel__hint" :title="update.source">{{ checked }}</p>
    <p v-if="lastLine" class="instance-panel__hint" :data-tone="lastLine.tone" data-test="last-restart">{{ lastLine.text }}</p>
    <BaseNotice v-if="applyError" tone="bad" icon="i-lucide-circle-alert">{{ applyError }}</BaseNotice>
    <InstanceUpdateActs :checking="checking" :updatable="updatable" :applying="applying" :updating="updating" :versions="versions" @check="$emit('check')" @apply="(...v) => $emit('apply', ...v)" />
  </section>
</template>
