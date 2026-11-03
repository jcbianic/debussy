<script setup lang="ts">
// Conversations : les fils simulés dans la démo ; sur un cœur qui sert le courrier, les conversations directes avec le maestro et les
// départements (liste relue toutes les 20 s, fil ouvert toutes les 10 s, comme l'ancien onglet du Courrier). Écrire passe par `mail-send`.
import { deptSubject, newThreadId, sendCommand } from "~/utils/mail";
useHead({ title: "Conversations · Debussy" });
const M = L.mail;
const route = useRoute();
const router = useRouter();
const { gw, vThreads: threads, thread, mailLive } = useConsole();
const mail = useMail();
const shown = computed(() => gw.has("conversations") || mailLive.value);
const activeId = ref<string>(String(route.query.t ?? ""));
const active = computed(() => thread(activeId.value));
const composing = ref(false);
// Sans ?t=, le premier fil (qui attend ta réponse d'abord) ; sur un cœur, la liste arrive après la page : il s'ouvre dès qu'elle est là.
watch(threads, (l) => { if (!activeId.value && !composing.value) activeId.value = l.find((t) => t.state === "waiting-you")?.id ?? l[0]?.id ?? ""; }, { immediate: true });
watch(activeId, (id) => {
  if (id && route.query.t !== id) void router.replace({ query: { ...route.query, t: id } });
  if (id && mailLive.value) void mail.loadThread(id);
}, { immediate: true });
usePoll(() => (mailLive.value ? mail.refresh() : undefined), 20_000);
usePoll(() => (mailLive.value && activeId.value ? mail.loadThread(activeId.value) : undefined), 10_000);

// Les archivées du courrier, repliées sous la liste ; elles s'ouvrent comme les autres.
const archived = computed(() => (mailLive.value ? (mail.view.value?.threads ?? []).filter((r) => r.archived).flatMap((r) => thread(r.id) ?? []) : []));

// Nouvelle conversation : un destinataire, un premier message ; le fil `dept-<destinataire>-<horodatage>` naît avec lui.
const recipients = computed(() => mail.view.value?.recipients ?? []);
const writable = computed(() => mailLive.value && mail.can("mail-send"));
const to = ref("governor");
const first = ref("");
const newError = ref("");
function compose() {
  if (!recipients.value.some((r) => r.id === to.value)) to.value = recipients.value[0]?.id ?? "governor";
  newError.value = "";
  composing.value = true;
}
async function startConversation() {
  if (mail.busy.value) return;
  const id = newThreadId(deptSubject(to.value), new Date());
  const b = sendCommand(to.value, first.value, id, { noteRequired: M.empty, tooLong: M.tooLong, empty: M.empty });
  if (!b.ok) { newError.value = b.error; return; }
  // Optimiste : la conversation s'ouvre au geste, avec son message ; refusée, le formulaire revient avec le texte et le refus dit.
  const text = first.value, previous = activeId.value;
  first.value = ""; newError.value = ""; composing.value = false; activeId.value = id;
  const r = await mail.send(b.command, id);
  if (!r.ok) { first.value = text; newError.value = `${M.failed} · ${mail.said(r)}`; composing.value = true; activeId.value = previous; }
}
function pick(id: string) { composing.value = false; activeId.value = id; }
</script>

<template>
  <ComingSoon v-if="!shown" title="Conversations" text="Parler aux agents et intervenir dans une session arrive avec le cœur : il ne produit pas encore de fils de discussion." />
  <div v-else class="page">
    <aside class="list" aria-label="Fils">
      <h1>Conversations</h1>
      <button v-if="writable" type="button" class="new" :aria-pressed="composing" @click="compose"><UIcon name="i-lucide-plus" class="size-4" />{{ M.newConversation }}</button>
      <p v-if="mailLive && mail.error.value" class="err" role="alert">{{ M.loadFailed }} · {{ mail.error.value }}</p>
      <ThreadList :active-id="composing ? null : activeId" @select="pick" />
      <p v-if="mailLive && !threads.length" class="hint">{{ M.noThreads }}</p>
      <details v-if="archived.length" class="arch">
        <summary>{{ M.archived(archived.length) }}</summary>
        <button v-for="t in archived" :key="t.id" type="button" class="item" :aria-current="!composing && activeId === t.id ? 'true' : undefined" @click="pick(t.id)">
          <b>{{ t.title }}</b><small>{{ t.agent }} · {{ ago(t.lastMin) }}</small>
        </button>
      </details>
    </aside>
    <section v-if="composing" class="view" :aria-label="M.newConversation">
      <header class="vh"><div><h2>{{ M.newConversation }}</h2></div></header>
      <form class="first" @submit.prevent="startConversation">
        <label>{{ M.to }} <select v-model="to"><option v-for="r in recipients" :key="r.id" :value="r.id">{{ r.name }}</option></select></label>
        <UTextarea v-model="first" :rows="4" autoresize :maxrows="10" class="w-full" :placeholder="M.write" :aria-label="M.writeLabel" @keydown.meta.enter.prevent="startConversation" @keydown.ctrl.enter.prevent="startConversation" />
        <div class="acts">
          <UButton type="submit" size="sm" icon="i-lucide-arrow-up" :label="mail.busy.value ? M.sending : M.send" :disabled="!first.trim() || mail.busy.value" />
          <UButton type="button" size="sm" color="neutral" variant="ghost" :label="M.cancel" @click="composing = false" />
        </div>
        <p v-if="newError" class="err" role="alert">{{ newError }}</p>
      </form>
    </section>
    <section v-else-if="active" class="view" :aria-label="active.title">
      <header class="vh">
        <div>
          <h2>{{ active.title }}</h2>
          <p>{{ active.agent }} · {{ { card: "carte " + active.ref, session: "session " + active.ref, direct: "conversation directe" }[active.kind] }}</p>
        </div>
        <div class="acts">
          <UButton v-if="active.kind === 'card'" :to="`/board/tasks/${active.ref}`" label="Ouvrir la carte" icon="i-lucide-square-kanban" color="neutral" variant="outline" size="sm" />
          <UButton v-if="active.kind === 'session'" :to="`/sessions/${active.ref}`" label="Entrer dans la session" icon="i-lucide-log-in" color="neutral" variant="outline" size="sm" />
        </div>
      </header>
      <p v-if="mailLive && mail.threadError.value" class="err" role="alert">{{ M.loadFailed }} · {{ mail.threadError.value }}</p>
      <ThreadView :thread-id="active.id" />
    </section>
    <p v-else class="none">{{ mailLive ? (threads.length ? M.pick : M.noThreads) : "Aucune conversation dans ce contexte." }}</p>
  </div>
</template>

<style scoped>
.page { display: grid; grid-template-columns: 340px minmax(0, 1fr); height: calc(100dvh - 52px); }
.list { padding: 20px 14px; border-right: 1px solid var(--sk-line); overflow-y: auto; }
h1 { margin: 0 6px 14px; font: var(--sk-title-weight) 22px/1.1 var(--sk-font-display); }
.new { width: 100%; display: flex; align-items: center; gap: 8px; margin-bottom: 10px; padding: 8px 10px; border: 1px dashed var(--sk-line2); border-radius: var(--sk-radius); background: none; color: inherit; font: inherit; font-size: 13.5px; cursor: pointer; }
.new:hover, .new[aria-pressed="true"] { background: var(--sk-sunk); }
.arch { margin-top: 14px; font-size: 13px; color: var(--sk-ink2); }
.arch summary { padding: 4px 10px; cursor: pointer; }
.item { width: 100%; display: flex; flex-direction: column; padding: 8px 10px; border: 0; border-radius: var(--sk-radius); background: none; color: inherit; text-align: left; font: inherit; cursor: pointer; line-height: 1.3; }
.item:hover { background: var(--sk-sunk); }
.item[aria-current] { background: var(--sk-sunk); box-shadow: inset 0 0 0 1px var(--sk-line2); }
.item b { font-size: 13.5px; font-weight: 500; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.item small { font-size: 11.5px; color: var(--sk-ink3); }
.view { display: flex; flex-direction: column; min-height: 0; padding: 16px 28px 20px; width: 100%; }
.vh { display: flex; justify-content: space-between; align-items: flex-start; gap: 16px; padding-bottom: 12px; margin-bottom: 8px; border-bottom: 1px solid var(--sk-line); }
.vh h2 { margin: 0; font: var(--sk-title-weight) 20px/1.2 var(--sk-font-display); }
.vh p { margin: 4px 0 0; font-size: 12.5px; color: var(--sk-ink3); }
.first { display: flex; flex-direction: column; gap: 10px; max-width: 78ch; }
.first label { display: flex; align-items: center; gap: 8px; font-size: 13px; color: var(--sk-ink2); }
.first select { padding: 5px 8px; border: 1px solid var(--sk-line2); border-radius: var(--sk-radius); background: transparent; color: inherit; font: inherit; }
.acts { display: flex; gap: 8px; }
.err { margin: 6px 0; font-size: 12.5px; color: var(--sk-bad, #b3261e); }
.hint { padding: 8px 10px; font-size: 13px; color: var(--sk-ink3); }
@media (max-width: 900px) { .page { grid-template-columns: 1fr; height: auto; } }
.none { padding: 40px 28px; color: var(--sk-ink3); }
</style>
