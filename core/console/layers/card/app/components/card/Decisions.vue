<script setup lang="ts">
// The decisions a card awaits, as its board names them: each with its options (a green one opens the way, the others go back to
// its orchestrator with their note). An option that asks for a note is chosen once it is written. The card computes what it awaits;
// this draws it and says what was chosen.
import type { CardChoice, CardDecision } from "../../utils/cards";

defineProps<{ decisions: CardDecision[]; busy: boolean; failure: string }>();
const emit = defineEmits<{ decide: [choice: CardChoice] }>();
const notes = ref<Record<string, string>>({});
function choose(decision: string, option: string) {
  emit("decide", { decision, option, note: (notes.value[decision] ?? "").trim() });
  notes.value = { ...notes.value, [decision]: "" };
}
</script>

<template>
  <ul class="card-decisions" data-test="card-decisions">
    <li v-for="x in decisions" :key="x.id" class="card-decision" :data-decision="x.id">
      <p class="card-decision-title"><b>{{ x.label }}</b><small v-if="x.on.length"> sur {{ x.on.join(", ") }}</small></p>
      <UTextarea v-model="notes[x.id]" class="field-wide" :rows="2" placeholder="Une note, pour l'orchestrateur" :data-test="`card-note-${x.id}`" />
      <div class="card-options">
        <UButton
          v-for="o in x.options" :key="o.id" size="sm" :color="o.green ? 'primary' : 'neutral'" :variant="o.green ? 'solid' : 'outline'"
          :label="o.label" :loading="busy" :disabled="!cardCanChoose(o, notes[x.id] ?? '')" :data-test="`card-option-${x.id}-${o.id}`"
          @click="choose(x.id, o.id)"
        />
      </div>
    </li>
  </ul>
  <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
</template>
