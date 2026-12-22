<script setup lang="ts">
import type { StepRead } from "../../composables/useSessionVerbatim";
import type { TraceStep } from "../../utils/sessions";

const props = defineProps<{ steps: TraceStep[]; live: boolean; n: number; open?: boolean; reads?: Record<string, Pick<StepRead, "state" | "step">> }>();
defineEmits<{ unfold: [n: number, i: number]; retry: [n: number, i: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const open = ref(!!props.open);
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
        <SessionTool v-if="s.tool" :tool="s.tool" :read="reads?.[`${n}:${i}`]" @unfold="$emit('unfold', n, i)" @retry="$emit('retry', n, i)" />
        <SessionSay v-else :text="s.say" :size="s.say_size" :cut="s.say_cut" :read="reads?.[`${n}:${i}`]" @unfold="$emit('unfold', n, i)" @retry="$emit('retry', n, i)" />
      </li>
    </ol>
  </div>
</template>
