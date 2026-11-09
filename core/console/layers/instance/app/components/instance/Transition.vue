<script setup lang="ts">
// A restart or an update, followed from the page: its steps (asked, going on while the gateway and the console do not answer, back),
// then, back, how it went; it is then closed.
import type { Restarted, Transition } from "../../utils/instance";

const props = defineProps<{ transition: Transition; last: Restarted | null; now: number }>();
defineEmits<{ dismiss: [] }>();
const outcome = computed(() => (props.transition.phase === "back" ? instanceLastRestart(props.last, (iso) => ago(iso, props.now)) : null));
</script>

<template>
  <section class="instance-transition" :data-phase="transition.phase" data-test="transition" aria-live="polite">
    <header class="instance-transition__head">
      <UIcon :name="transition.phase === 'back' ? 'i-lucide-circle-check' : 'i-lucide-loader'" class="icon-m" :data-spin="transition.phase !== 'back' || undefined" />
      <b>{{ instanceTransitionTitle(transition) }}</b>
      <button v-if="transition.phase === 'back'" type="button" class="instance-transition__close" aria-label="Fermer" data-test="transition-close" @click="$emit('dismiss')">
        <UIcon name="i-lucide-x" class="icon-s" />
      </button>
    </header>
    <ol class="instance-steps">
      <li v-for="s in instanceTransitionSteps(transition)" :key="s.label" :data-state="s.state">
        <UIcon v-if="s.state === 'done'" name="i-lucide-check" class="icon-s" />{{ s.label }}
      </li>
    </ol>
    <p v-if="outcome" class="instance-transition__outcome" :data-tone="outcome.tone" data-test="transition-outcome">{{ outcome.text }}</p>
    <p v-else-if="transition.phase === 'down'" class="instance-panel__hint">La passerelle et la console ne répondent pas pendant ce temps ; la page revient d'elle-même. Les sessions qui tournent continuent.</p>
  </section>
</template>
