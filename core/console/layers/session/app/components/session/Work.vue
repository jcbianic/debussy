<script setup lang="ts">
// What a run did on the way, folded into one line (« Travail · 2 remarques · 7 outils · 1 échec », its tools summed up; while it goes,
// the last thing it said), unfolded with a click to its steps in order: what it said, each tool it called. Nothing before its first
// step. Its line and its steps flow into the line it is drawn in (the agent's), the steps on a line of their own.
import type { TraceStep } from "../../utils/sessions";

const props = defineProps<{ steps: TraceStep[]; live: boolean }>();
const { t } = useI18n();
const tongue = useTongue();
const open = ref(false);
const work = computed(() => runWork(props.steps, tongue.value));
</script>

<template>
  <div v-if="steps.length" class="work" data-test="work">
    <button type="button" class="work__line" :aria-expanded="open" @click="open = !open">
      <UIcon :name="open ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="icon-s" />
      <b>{{ live ? t('session.work.live') : t('session.work.done') }}</b>
      <span>{{ work.count }}</span>
      <span v-if="!open" class="work__hint">{{ live ? work.latest : work.tools }}</span>
    </button>
    <ol v-if="open" class="work__steps">
      <li v-for="(s, i) in steps" :key="i">
        <SessionTool v-if="s.tool" :tool="s.tool" />
        <template v-else>
          <BaseMarkdown :text="s.say" />
          <div v-if="s.say_cut" class="cut" role="note">{{ shownOf(s.say, s.say_size, tongue) }}</div>
        </template>
      </li>
    </ol>
  </div>
</template>
