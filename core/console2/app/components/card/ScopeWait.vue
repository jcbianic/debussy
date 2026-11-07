<script setup lang="ts">
// Le périmètre qu'un builder de contexte (un contexte déclaré…) a écrit puis déposé en s'arrêtant sur `AWAITING-VERDICT` : il ne code pas avant ton verdict.
// Le texte est celui de sa session (intention, critères d'acceptation, questions qu'il n'a pas pu trancher) ; Valider, Renvoyer et Rejeter sont dans
// la barre du bas (`CardVerdict`), qui reprend la session du builder avec `approved`, `changes: <note>` ou `rejected` (via le gouverneur).
const props = defineProps<{ scope: { session: string; since: string; text: string } }>();
const lines = computed(() => props.scope.text.split("\n"));
const path = computed(() => (lines.value[0] ?? "").replace(/^AWAITING-VERDICT:\s*/, ""));
const body = computed(() => lines.value.slice(1).join("\n").trim());
const when = computed(() => (props.scope.since ? new Date(props.scope.since).toLocaleString("fr-FR", { weekday: "short", hour: "2-digit", minute: "2-digit" }) : ""));
</script>

<template>
  <section class="scope" aria-label="Périmètre proposé par le builder">
    <header>
      <h2><UIcon name="i-lucide-clipboard-check" class="size-4" />Périmètre proposé par le builder</h2>
      <p class="meta"><span v-if="when">écrit {{ when }}</span><code v-if="path">{{ path }}</code></p>
    </header>
    <pre class="txt">{{ body || "Le builder n'a pas rédigé de détail : lis le fichier du périmètre dans sa branche." }}</pre>
  </section>
</template>

<style scoped>
.scope { margin: 0 0 14px; padding: 12px 14px; border: 1px solid var(--sk-accent); border-radius: var(--sk-radius); background: color-mix(in oklab, var(--sk-accent) 7%, transparent); }
h2 { display: flex; align-items: center; gap: 7px; margin: 0; font-size: 14px; color: var(--sk-ink); }
.meta { display: flex; flex-wrap: wrap; gap: 10px; margin: 2px 0 8px; font-size: 12px; color: var(--sk-ink2); }
code { font-size: 11.5px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.txt { margin: 0; max-height: 360px; overflow: auto; white-space: pre-wrap; overflow-wrap: anywhere; font: 13px/1.5 var(--sk-font-ui); color: var(--sk-ink); }
</style>
