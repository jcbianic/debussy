<script setup lang="ts">
// Debussy, the engine that runs the instance: the track of versions (the running one, those above), what the last check says and
// when, how the last restart went, and the acts: check now, update (from a checkout, in two steps; nothing to do while one goes on).
import type { Restarted, UpdateCheck } from "../../utils/instance";

const props = defineProps<{
  update: UpdateCheck | null; checking: boolean; checkError: string; last: Restarted | null; now: number;
  updatable: boolean; applying: boolean; updating: boolean; applyError: string;
}>();
const emit = defineEmits<{ check: []; apply: [] }>();
const confirming = ref(false);
function confirm() { confirming.value = false; emit("apply"); }
const verdict = computed(() => (props.update ? updateVerdict(props.update) : null));
const lastLine = computed(() => instanceLastRestart(props.last, (iso) => ago(iso, props.now)));
</script>

<template>
  <section class="instance-panel" data-test="updates">
    <header class="instance-panel__head">
      <h2>Debussy</h2>
      <BasePill v-if="verdict" :tone="verdict.tone" outline>{{ update?.behind.length ? "en retard" : "à jour" }}</BasePill>
    </header>
    <ol v-if="update" class="instance-track" aria-label="Versions">
      <li v-for="s in instanceVersionTrack(update)" :key="s.label" :data-at="s.at"><span class="instance-track__dot" />{{ s.label }}</li>
    </ol>
    <BaseNotice v-if="checkError" tone="bad" icon="i-lucide-unplug">{{ checkError }}</BaseNotice>
    <p v-if="verdict" class="instance-panel__text" data-test="verdict">{{ verdict.text }}</p>
    <p v-if="update" class="instance-panel__hint" :title="update.source">Vérifié {{ ago(update.checked_at, now) }} (ce qu'il suit : dans le rail)</p>
    <p v-if="lastLine" class="instance-panel__hint" :data-tone="lastLine.tone" data-test="last-restart">{{ lastLine.text }}</p>
    <BaseNotice v-if="applyError" tone="bad" icon="i-lucide-circle-alert">{{ applyError }}</BaseNotice>
    <div class="instance-panel__acts">
      <UButton color="neutral" variant="ghost" size="sm" icon="i-lucide-refresh-cw" label="Vérifier maintenant" :loading="checking" data-test="check" @click="$emit('check')" />
      <template v-if="updatable">
        <UButton v-if="!confirming" size="sm" color="neutral" variant="outline" icon="i-lucide-download" label="Mettre à jour" :loading="applying || updating" :disabled="updating"
                 data-test="apply" @click="confirming = true" />
        <template v-else>
          <UButton size="sm" icon="i-lucide-download" label="Confirmer : tirer le dépôt et redémarrer" data-test="apply-confirm" @click="confirm" />
          <UButton size="sm" color="neutral" variant="ghost" label="Annuler" @click="confirming = false" />
        </template>
      </template>
    </div>
  </section>
</template>
