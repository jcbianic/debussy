<script setup lang="ts">
import { BOARD_AGENT, inScope } from "~/composables/useChatDock";
import { newThreadId, sendCommand } from "~/utils/mail";
// Dock global : disponible depuis n'importe quel écran, sans quitter la page courante.
const dock = useChatDock();
const { thread, vThreads: threads, session, card, mailLive } = useConsole();
const core = useSessions();
const mail = useMail();
const current = computed(() => (dock.threadId.value ? thread(dock.threadId.value) : undefined));
// Le lieu de ce qui est discuté : la session elle-même (démo ou cœur), ou la session en cours de la carte.
const place = computed(() => {
  const t = current.value;
  if (!t?.ref) return undefined;
  if (t.kind === "session") return session(t.ref)?.where ?? core.list.value?.find((s) => s.id === t.ref)?.where;
  return t.kind === "card" ? card(t.ref)?.where : undefined;
});
// Ouvert depuis un board (proposition 2026-11-04-d24) : l'historique de ses fils `board-<kind>-…` et « Nouvelle discussion », avec AIOps.
const scope = computed(() => dock.scope.value);
const scoped = computed(() => inScope(threads.value, scope.value));
const composing = ref(false);
const first = ref("");
const newError = ref("");
const onThreadList = computed(() => !current.value && !composing.value);
watchEffect(() => { if (!scope.value && dock.open.value && !dock.threadId.value && threads.value[0]) dock.threadId.value = threads.value.find((t) => t.state === "waiting-you")?.id ?? threads.value[0].id; });
watch(scope, () => { composing.value = false; newError.value = ""; });
// « Discuter de ce fichier » : le brouillon ouvre « Nouvelle discussion » pré-rempli. Enregistré APRÈS le watcher de portée, qui remet `composing`
// à faux quand le dock vient d'ailleurs que du board : dans le même tour, le brouillon passe le dernier. Vidé une fois repris, pour qu'un même fichier rouvre.
watch(() => dock.draft.value, (d) => {
  if (!d) return;
  first.value = d; newError.value = ""; composing.value = true; dock.draft.value = "";
}, { immediate: true });
// Hors de la page Conversations, personne ne relit le courrier : le dock d'un board le relit lui-même, et le fil ouvert.
usePoll(() => (mailLive.value && scope.value ? mail.refresh() : undefined), 20_000);
usePoll(() => (mailLive.value && scope.value && dock.threadId.value ? mail.loadThread(dock.threadId.value) : undefined), 10_000);
watch(() => dock.threadId.value, (id) => { if (id && scope.value && mailLive.value) void mail.loadThread(id); });
const canStart = computed(() => !!scope.value && mailLive.value && mail.can("mail-send"));
// Le fil naît avec le premier message du Directeur ; AIOps y reçoit, à son premier tour, l'état du board figé (converse.py `_board`).
async function start() {
  if (!scope.value || mail.busy.value) return;
  const id = newThreadId(scope.value.slice(0, -1), new Date());
  const b = sendCommand(BOARD_AGENT, first.value, id, { noteRequired: L.mail.empty, tooLong: L.mail.tooLong, empty: L.mail.empty });
  if (!b.ok) { newError.value = b.error; return; }
  const r = await mail.send(b.command, id);
  if (!r.ok) { newError.value = `${L.mail.failed} · ${mail.said(r)}`; return; }
  first.value = ""; newError.value = ""; composing.value = false; dock.threadId.value = id;
}
function back() { composing.value = false; dock.threadId.value = null; }
defineShortcuts({ escape: () => (dock.open.value = false) });
</script>

<template>
  <aside class="dock" aria-label="Conversation avec les agents">
    <header class="top">
      <UButton v-if="!onThreadList" icon="i-lucide-arrow-left" variant="ghost" color="neutral" size="sm" :aria-label="scope ? 'Discussions du board' : 'Toutes les conversations'" @click="back" />
      <h2>{{ composing ? "Nouvelle discussion" : current?.title ?? (scope ? "Discussions du board" : "Conversations") }}</h2>
      <UBadge v-if="place" :label="place" :icon="place === 'cloud' ? 'i-lucide-cloud' : 'i-lucide-laptop'" color="neutral" variant="subtle" size="sm" :title="`La session tourne en ${place}`" />
      <UButton v-if="current?.kind === 'session'" :to="`/sessions/${current.ref}`" icon="i-lucide-log-in" variant="ghost" color="neutral" size="sm" aria-label="Entrer dans la session" @click="dock.open.value = false" />
      <UButton icon="i-lucide-x" variant="ghost" color="neutral" size="sm" aria-label="Fermer" @click="dock.open.value = false" />
    </header>
    <form v-if="composing" class="first" @submit.prevent="start">
      <p class="hint">Avec AIOps · l'état du board est joint une fois, à l'ouverture, daté.</p>
      <UTextarea v-model="first" :rows="4" autoresize :maxrows="10" autofocus class="w-full" placeholder="Ta question sur le board…" :aria-label="L.mail.writeLabel" @keydown.meta.enter.prevent="start" @keydown.ctrl.enter.prevent="start" />
      <div class="acts">
        <UButton type="submit" size="sm" icon="i-lucide-arrow-up" :label="mail.busy.value ? L.mail.sending : L.mail.send" :disabled="!first.trim() || mail.busy.value" />
        <UButton type="button" size="sm" color="neutral" variant="ghost" :label="L.mail.cancel" @click="composing = false" />
      </div>
      <p v-if="newError" class="err" role="alert">{{ newError }}</p>
    </form>
    <template v-else-if="onThreadList">
      <button v-if="canStart" type="button" class="new" @click="composing = true; newError = ''"><UIcon name="i-lucide-plus" class="size-4" />Nouvelle discussion</button>
      <!-- SUP-12 : le Board Master ne se discute pas ici (un réveil asynchrone, plafonné) : le lien mène au compositeur de Supervision. -->
      <NuxtLink v-if="scope === 'board-self-'" class="new" to="/control/supervision?to=boardmaster#composer"><UIcon name="i-lucide-crown" class="size-4" />Écrire au Board Master</NuxtLink>
      <ThreadList :scope="scope" @select="(id) => (dock.threadId.value = id)" />
      <p v-if="scope && !scoped.length" class="hint">Aucune discussion ouverte depuis ce board.</p>
    </template>
    <ThreadView v-else :thread-id="current!.id" />
  </aside>
</template>

<style scoped>
.dock { position: fixed; right: 16px; bottom: 16px; top: 68px; z-index: 40; width: min(420px, calc(100vw - 32px)); display: flex; flex-direction: column; gap: 10px; padding: 12px; background: var(--sk-surface); border: 1px solid var(--sk-line2); border-radius: calc(var(--sk-radius) * 1.5); box-shadow: 0 24px 60px -24px rgb(0 0 0 / .5); animation: in .22s cubic-bezier(.2, .8, .2, 1); }
@keyframes in { from { opacity: 0; transform: translateX(14px); } }
.top { display: flex; align-items: center; gap: 4px; }
h2 { margin: 0; flex: 1; min-width: 0; font: 600 14px/1.2 var(--sk-font-ui); overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.new { width: 100%; display: flex; text-decoration: none; align-items: center; gap: 8px; padding: 8px 10px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); background: none; color: inherit; font: inherit; font-size: 13.5px; cursor: pointer; }
.new:hover { background: var(--sk-sunk); }
.first { display: flex; flex-direction: column; gap: 8px; }
.acts { display: flex; gap: 6px; }
.hint { margin: 0; padding: 0 4px; font-size: 12.5px; color: var(--sk-ink3); }
.err { margin: 0; font-size: 12.5px; color: var(--sk-danger, var(--sk-warn)); }
</style>
