<script setup lang="ts">
// The states a card may be moved to: a menu of the moves its board offers, one it refuses greyed out with its reason, and the
// button that asks for the one chosen. Presenter: it takes the moves (the brick computed them), it emits the state chosen. The
// component's attributes go to the menu.
import type { Move } from "../../utils/moves";

defineOptions({ inheritAttrs: false });
defineProps<{ moves: Move[]; busy: boolean }>();
const emit = defineEmits<{ move: [to: string] }>();
const next = ref("");
function submit() { if (next.value) { emit("move", next.value); next.value = ""; } }
</script>

<template>
  <form class="inline-form" @submit.prevent="submit">
    <select v-model="next" class="select" :aria-label="$t('shell.moves.label')" v-bind="$attrs">
      <option value="">{{ $t('shell.moves.placeholder') }}</option>
      <option v-for="m in moves" :key="m.state" :value="m.state" :disabled="!!m.refused">{{ moveText(m) }}</option>
    </select>
    <UButton type="submit" size="sm" color="neutral" variant="outline" :label="$t('shell.moves.submit')" :loading="busy" :disabled="!next" data-test="moves-submit" />
  </form>
</template>
