<script setup lang="ts">
// Écrire à un superviseur (SUP-12) : un task-master vivant ou le Board Master (même sans prompt ou coupé : le message l'attend). Le message
// est déposé dans sa boîte, il ne réveille personne : le tick le lit à son prochain passage, et le compositeur dit quand les réveils du
// destinataire sont coupés (SUP_WAKE pour un task-master, SUP_BM pour le Board Master : coupé, le message attend non lu).
// Ce n'est pas un geste sur une carte : ni réponse, ni Go, ni relance.
import type { SupervisionView } from "../../../contract-guildery/supervision";

const props = defineProps<{ view: SupervisionView; sending: boolean; initialTo?: string }>();
const emit = defineEmits<{ send: [to: string, text: string, done: (ok: boolean, message: string) => void] }>();
const MAX = 2000;
const options = computed(() => recipients(props.view).map((r) => ({ value: r.id, label: r.label })));
const to = ref(options.value.some((o) => o.value === props.initialTo) ? props.initialTo! : options.value[0]?.value ?? "boardmaster");
const text = ref("");
const note = computed(() => modeNote(props.view, to.value));
const refused = ref("");
const blocked = computed(() => props.view.paused === "NO_IMPROVE");
const can = computed(() => !props.sending && !blocked.value && !!text.value.trim() && text.value.length <= MAX);

function submit() {
  if (!can.value) return;
  refused.value = "";
  emit("send", to.value, text.value, (ok, message) => {
    if (ok) text.value = "";
    else refused.value = message;
  });
}
</script>

<template>
  <section id="composer" class="comp" aria-label="Écrire à un superviseur">
    <h2>Écrire à un superviseur</h2>
    <p v-if="note" class="note" role="note"><UIcon name="i-lucide-moon" class="size-4" />{{ note }}</p>
    <div class="fields">
      <USelect v-model="to" :items="options" value-key="value" class="to" aria-label="Destinataire" />
      <UTextarea v-model="text" :rows="3" :maxlength="MAX" autoresize class="txt" placeholder="Ce que tu veux qu'il regarde ou sache (il le lira à son prochain réveil)" @keydown.meta.enter.prevent="submit" @keydown.ctrl.enter.prevent="submit" />
    </div>
    <div class="foot">
      <span class="count">{{ text.length }}/{{ MAX }}</span>
      <p v-if="refused" class="err" role="alert">{{ refused }}</p>
      <UButton icon="i-lucide-send" label="Déposer" :loading="sending" :disabled="!can" @click="submit" />
    </div>
  </section>
</template>

<style scoped>
.comp { min-width: 0; padding: 14px 16px; background: var(--sk-raised); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); display: flex; flex-direction: column; gap: 10px; scroll-margin-top: 16px; }
h2 { margin: 0; font: 600 12px/1.2 var(--sk-font-mono); letter-spacing: .08em; text-transform: uppercase; color: var(--sk-ink2); }
.note { display: flex; align-items: flex-start; gap: 8px; margin: 0; padding: 8px 10px; border-radius: var(--sk-radius); background: var(--sk-sunk); font-size: 12.5px; color: var(--sk-ink2); }
.note > :first-child { flex: none; margin-top: 2px; }
.fields { display: flex; flex-wrap: wrap; gap: 8px; align-items: flex-start; }
.to { min-width: 200px; flex: 0 1 240px; }
.txt { flex: 1 1 320px; min-width: 0; }
.foot { display: flex; align-items: center; flex-wrap: wrap; gap: 8px; }
.count { font: 11.5px var(--sk-font-mono); color: var(--sk-ink3); }
.err { margin: 0; flex: 1 1 200px; font-size: 12.5px; color: var(--sk-bad); }
.foot > :last-child { margin-left: auto; }
</style>
