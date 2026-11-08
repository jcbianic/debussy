<script setup lang="ts">
import { defaultTab, formatBadge, sizeLabel } from "~/composables/useBoardFiles";
import type { BoardTab } from "~/composables/useBoardFiles";
import { sheetKey } from "~/utils/sessionDag";
// « Définition » : le board décrit (ses étapes, ce qui y fait entrer une carte et ce qui l'en fait sortir) puis les fichiers qui le définissent (thèmes,
// pipeline, workflows), affichés tels quels, en lecture seule, dans un bottom sheet pleine largeur (~92 % de haut). Le texte brut va dans un <pre> :
// ni rendu markdown, ni v-html, aucune écriture (un changement passe par une carte et son Go). Le composant ne lit rien lui-même : `useBoardFiles`
// appelle la passerelle, BoardFlow dessine les étapes.
const props = defineProps<{ kind: "self" | "production"; canTalk?: boolean }>();
const T = L.boardDef;
const gw = useGateway();
const defs = useBoardFiles(props.kind);
const open = ref(false);
const tab = ref<BoardTab>("steps");
const tabs = [{ label: T.tabs.steps, value: "steps" }, { label: T.tabs.files, value: "files" }];
// « Discuter de ce fichier » : le dock s'ouvre sur « Nouvelle discussion » avec AIOps, pré-rempli du fichier ; seulement si le courrier est servi et écrivable.
const dock = useChatDock();
const mail = useMail();
const talk = computed(() => props.kind === "self" && !!props.canTalk && mail.can("mail-send"));
function discuss(path: string) { open.value = false; dock.showBoardFile("self", path); }
const load = () => void Promise.all([defs.refresh(), defs.refreshFlow()]);
onMounted(load);
watch(() => gw.live.value, load);
watch(open, (o) => {
  if (o) { tab.value = defaultTab(defs.flow.value, defs.files.value); void defs.open(); }
});
const current = computed(() => defs.files.value.find((f) => f.path === defs.path.value));

// Échap ferme le sheet, écouté sur le document en phase de capture tant qu'il est ouvert et arrêté (même motif que SubSessionSheet, commit 0d711c2) :
// les defineShortcuts({ escape }) du dock et du menu préviennent l'événement avant la primitive, qui ne ferme alors pas ; arrêté ici, il ne ferme que le
// sheet. Les flèches passent. Le focus peut être sur la bascule ou dans le texte : `sheetKey` ne tait que les champs de saisie.
function onKeydown(e: KeyboardEvent) {
  const t = e.target as HTMLElement | null;
  const k = sheetKey({ key: e.key, altKey: e.altKey, ctrlKey: e.ctrlKey, metaKey: e.metaKey, shiftKey: e.shiftKey, targetTag: t?.tagName ?? "", editable: !!t?.isContentEditable });
  if (k !== "close") return;
  e.preventDefault();
  e.stopPropagation();
  open.value = false;
}
watch(open, (o) => {
  if (o) document.addEventListener("keydown", onKeydown, true);
  else document.removeEventListener("keydown", onKeydown, true);
}, { flush: "post" });
onBeforeUnmount(() => document.removeEventListener("keydown", onKeydown, true));
</script>

<template>
  <UTooltip v-if="defs.available.value" :text="T.description">
    <UButton icon="i-lucide-file-cog" :label="T.open" color="neutral" variant="outline" :aria-label="T.openAria" :aria-pressed="open" @click="open = !open" />
  </UTooltip>
  <USlideover
    v-if="defs.available.value" v-model:open="open" side="bottom" :title="T.title" :description="T.description"
    :ui="{ content: 'h-[92dvh] max-w-none rounded-t-lg' }"
  >
    <template #close>
      <UButton icon="i-lucide-x" color="neutral" variant="ghost" size="sm" :aria-label="T.closeAria" />
    </template>
    <template #body>
      <div class="def">
        <UTabs v-model="tab" :items="tabs" :content="false" size="sm" variant="pill" color="neutral" class="w-auto" />
        <section v-if="tab === 'steps'" class="steps" aria-live="polite">
          <BoardFlow v-if="defs.flow.value" :flow="defs.flow.value" />
          <p v-else-if="defs.error.value" class="err" role="alert">{{ T.failed(defs.error.value) }}</p>
          <p v-else class="hint">{{ T.empty }}</p>
        </section>
        <div v-else class="files-tab">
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
      </div>
    </template>
  </USlideover>
</template>

<style scoped>
.def { display: flex; flex-direction: column; gap: 14px; min-height: 0; }
.steps { min-width: 0; }
.files-tab { display: grid; grid-template-columns: minmax(0, 1fr); gap: 14px; min-height: 0; }
@media (min-width: 900px) {
  .files-tab { grid-template-columns: minmax(260px, 340px) minmax(0, 1fr); align-items: start; }
}
.view { min-width: 0; display: flex; flex-direction: column; gap: 10px; }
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
.text { margin: 0; padding: 12px; max-height: 70dvh; overflow: auto; border-radius: var(--sk-radius); background: var(--sk-sunk); font: 12.5px/1.5 var(--sk-font-mono); white-space: pre; tab-size: 2; }
.hint { margin: 0; font-size: 12.5px; color: var(--sk-ink3); }
.err { margin: 0; font-size: 12.5px; color: var(--sk-danger, var(--sk-warn)); }
</style>
