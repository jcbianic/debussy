<script setup lang="ts">
import { formatBadge, sizeLabel } from "~/composables/useBoardFiles";
// « Définition » : les fichiers qui définissent le board (thèmes, pipeline, workflows), affichés tels quels, en lecture seule. Le texte brut
// va dans un <pre> : ni rendu markdown, ni v-html, aucune écriture (un changement passe par une carte et son Go). Le composant ne lit rien
// lui-même : `useBoardFiles` appelle la passerelle.
const props = defineProps<{ kind: "self" | "production"; canTalk?: boolean }>();
const gw = useGateway();
const defs = useBoardFiles(props.kind);
const open = ref(false);
// « Discuter de ce fichier » : le dock s'ouvre sur « Nouvelle discussion » avec AIOps, pré-rempli du fichier ; seulement si le courrier est servi et écrivable.
const dock = useChatDock();
const mail = useMail();
const talk = computed(() => props.kind === "self" && !!props.canTalk && mail.can("mail-send"));
function discuss(path: string) { open.value = false; dock.showBoardFile("self", path); }
onMounted(() => void defs.refresh());
watch(() => gw.live.value, () => void defs.refresh());
watch(open, (o) => { if (o) void defs.open(); });
const current = computed(() => defs.files.value.find((f) => f.path === defs.path.value));
</script>

<template>
  <UTooltip v-if="defs.available.value" text="Les fichiers qui définissent ce board : thèmes, pipeline, workflows, en lecture seule">
    <UButton icon="i-lucide-file-cog" label="Définition" color="neutral" variant="outline" :aria-pressed="open" @click="open = !open" />
  </UTooltip>
  <USlideover v-if="defs.available.value" v-model:open="open" title="Définition du board" description="Les fichiers tels qu'ils sont, en lecture seule. Un changement passe par une carte et son Go." side="right" :ui="{ content: 'max-w-3xl' }">
    <template #body>
      <div class="def">
        <ul class="files" aria-label="Fichiers du board">
          <li v-for="f in defs.files.value" :key="f.path">
            <button type="button" class="file" :aria-pressed="f.path === defs.path.value" @click="defs.select(f.path)">
              <span class="lbl">{{ f.label }}</span>
              <span class="meta"><code class="path">{{ f.path }}</code><UBadge :label="formatBadge(f.path)" color="neutral" variant="subtle" size="sm" /><span class="num">{{ sizeLabel(f.bytes) }}</span></span>
            </button>
          </li>
        </ul>
        <section class="view" aria-live="polite">
          <p v-if="current" class="cur"><b>{{ current.label }}</b> <code>{{ current.path }}</code>
            <UButton v-if="talk" icon="i-lucide-messages-square" label="Discuter de ce fichier" size="sm" color="neutral" variant="outline" class="talk" @click="discuss(current.path)" /></p>
          <p v-if="defs.error.value" class="err" role="alert">{{ defs.error.value }}</p>
          <p v-else-if="defs.loading.value" class="hint">Lecture…</p>
          <pre v-else class="text" tabindex="0">{{ defs.text.value }}</pre>
        </section>
      </div>
    </template>
  </USlideover>
</template>

<style scoped>
.def { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
.files { list-style: none; margin: 0; padding: 0; display: flex; flex-direction: column; gap: 6px; }
.file { width: 100%; display: flex; flex-direction: column; gap: 3px; padding: 8px 10px; text-align: left; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: none; color: inherit; font: inherit; cursor: pointer; }
.file:hover { background: var(--sk-sunk); }
.file[aria-pressed="true"] { background: var(--sk-sunk); border-color: var(--sk-accent); }
.lbl { font-size: 13.5px; font-weight: 600; }
.meta { display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 12px; color: var(--sk-ink3); }
.path { font-family: var(--sk-font-mono); font-size: 12px; color: var(--sk-ink2); overflow-wrap: anywhere; }
.cur { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px 10px; font-size: 13px; color: var(--sk-ink2); }
.talk { margin-left: auto; }
.cur code { font-family: var(--sk-font-mono); font-size: 12px; }
.text { margin: 0; padding: 12px; max-height: 60vh; overflow: auto; border-radius: var(--sk-radius); background: var(--sk-sunk); font: 12.5px/1.5 var(--sk-font-mono); white-space: pre; tab-size: 2; }
.hint { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.err { margin: 0; font-size: 12.5px; color: var(--sk-danger, var(--sk-warn)); }
</style>
