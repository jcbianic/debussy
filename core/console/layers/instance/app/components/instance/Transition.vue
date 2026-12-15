<script setup lang="ts">
// A restart or an update, followed from the page: its steps (a restart's: asked, going on while the gateway and the console do not
// answer, back; an update's: the stages its cycle says, preparation while Debussy serves, ready, switch, pin), then, back, how it
// went and why when it failed; it is then closed.
import type { Phase, Transition } from "../../utils/instance";

const props = defineProps<{ transition: Transition; phase: Phase | null; clock: () => number }>();
defineEmits<{ dismiss: [] }>();
const { t } = useI18n();
const tongue = useTongue();
const { ago } = useFormat();
const outcome = computed<ReturnType<typeof instanceLastRestart> | null>((before) => keepSame(before, props.transition.phase === "back" ? instanceLastRestart(props.phase, (iso) => ago(iso, props.clock()), tongue.value) : null));   // from the page's clock, drawn again when it changes
const steps = computed(() => instanceTransitionSteps(props.transition, props.phase, tongue.value));
</script>

<template>
  <section class="instance-transition" :data-phase="transition.phase" :data-tone="outcome?.tone" data-test="transition" aria-live="polite">
    <header class="instance-transition__head">
      <UIcon :name="transition.phase !== 'back' ? 'i-lucide-loader' : phase?.state === 'failed' ? 'i-lucide-circle-alert' : 'i-lucide-circle-check'" class="icon-m" />
      <b>{{ instanceTransitionTitle(transition, phase, tongue) }}</b>
      <button v-if="transition.phase === 'back'" type="button" class="instance-transition__close" :aria-label="t('instance.close')" data-test="transition-close" @click="$emit('dismiss')">
        <UIcon name="i-lucide-x" class="icon-s" />
      </button>
    </header>
    <ol class="instance-steps">
      <li v-for="s in steps" :key="s.label" :data-state="s.state">
        <UIcon v-if="s.state === 'done'" name="i-lucide-check" class="icon-s" />{{ s.label }}
      </li>
    </ol>
    <p v-if="outcome" class="instance-transition__outcome" :data-tone="outcome.tone" data-test="transition-outcome">{{ outcome.text }}</p>
    <p v-else-if="transition.phase === 'down'" class="instance-panel__hint">{{ t("instance.transition.down") }}</p>
  </section>
</template>
