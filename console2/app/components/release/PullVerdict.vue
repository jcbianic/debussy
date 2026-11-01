<script setup lang="ts">
// Le verdict du Directeur sur une PR de la release (commande `pr-verdict`, = /api/pr de la v1). Un envoi à la fois ; le reçu d'un refus est
// affiché tel quel (message de la v1) ; au reçu `ok` la fiche est relue par la page (`done`).
import { NOTE_REQUIRED, PR_VERDICT_CHOICES, prVerdictCommand, sendPrVerdict, type PrVerdictChoice } from "~/utils/prVerdict";
const props = defineProps<{ id: string; pr: number }>();
const emit = defineEmits<{ done: [] }>();
const V = L.releases.pull.verdictForm;
const choice = ref<PrVerdictChoice | null>(null);
const note = ref("");
const busy = ref(false);
const message = ref("");
const failed = ref(false);
async function submit() {
  const r = prVerdictCommand(props.id, props.pr, choice.value, note.value);
  if ("field" in r) { failed.value = true; message.value = r.field === "note" ? V.needNote : V.pick; return; }
  busy.value = true; failed.value = false; message.value = V.sending;
  const receipt = await sendPrVerdict((command) => $fetch<unknown>("/api/command", { method: "POST", body: command, headers: { "X-Guildery": "1" }, ignoreResponseError: true }), r.command);
  busy.value = false;
  failed.value = !receipt.ok;
  message.value = receipt.ok ? V.sent : `${V.failed} : ${receipt.error.message}`;
  if (receipt.ok) { choice.value = null; note.value = ""; emit("done"); }
}
</script>

<template>
  <div class="r-stack" style="gap: 8px">
    <b>{{ V.title }}</b>
    <div class="r-seg" role="group" :aria-label="V.title"><button v-for="k in PR_VERDICT_CHOICES" :key="k" type="button" :aria-pressed="choice === k" :disabled="busy" @click="choice = choice === k ? null : k">{{ V.labels[k] }}</button></div>
    <template v-if="choice">
      <label class="r-cap" :for="`pv-note-${pr}`">{{ NOTE_REQUIRED.includes(choice) ? V.noteRequired : V.noteOptional }}</label>
      <textarea :id="`pv-note-${pr}`" v-model="note" rows="3" maxlength="3000" :disabled="busy" />
      <div class="r-act"><button type="button" class="r-btn" data-k="main" :disabled="busy" @click="submit">{{ busy ? V.sending : V.send }}</button>
        <button type="button" class="r-btn" :disabled="busy" @click="choice = null; message = ''">{{ V.cancel }}</button></div>
    </template>
    <div v-if="message" class="r-cap" :role="failed ? 'alert' : 'status'" :style="failed ? 'color: var(--sk-bad)' : ''">{{ message }}</div>
  </div>
</template>
