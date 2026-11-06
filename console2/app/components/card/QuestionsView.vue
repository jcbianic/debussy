<script setup lang="ts">
// Le présentateur de l'onglet Questions : un `vm` en entrée (utils/questionsView), des gestes en sortie. Ni passerelle, ni toast, ni clavier :
// tout cela est dans composables/useQuestionsOrchestrator. Seul l'état d'affichage (dépliages) vit ici.
import type { QuestionOption } from "~/data/types";
import { answerLabel, type QuestionsVM } from "~/utils/questionsView";
import { sendLabel } from "~/utils/answerDraft";

const props = defineProps<{ vm: QuestionsVM; err: string }>();
const emit = defineEmits<{ pick: [QuestionOption]; step: [number]; sendBatch: []; sendFree: []; sendAsk: []; dropDraft: [] }>();
const free = defineModel<string>("free", { required: true });
const ask = defineModel<string>("ask", { required: true });

const c = computed(() => props.vm.current);
const q = computed(() => c.value?.q);
// Plus rien d'ouvert : les questions répondues (gardées après le recadrage, lues du fil) se montrent d'emblée.
const showDone = ref(props.vm.open.length === 0);
const openThreads = ref<Set<string>>(new Set());
function toggle(id: string) { const s = new Set(openThreads.value); s.has(id) ? s.delete(id) : s.add(id); openThreads.value = s; }
</script>

<template>
  <div class="pane">
    <p v-if="!c" class="clear"><UIcon name="i-lucide-check-check" class="ic ok" />Rien ne t'attend ici. <span v-if="!vm.done.length" class="mute">Aucune question n'a été posée sur cette carte.</span><span v-else-if="vm.reframing" class="mute">AIOps recadre la carte avec ta réponse : Go et Ajuster reviennent avec le recadrage.</span></p>

    <section v-else-if="q" :key="q.id" class="q" aria-live="polite">
      <div class="stepper">
        <UButton icon="i-lucide-chevron-left" color="neutral" variant="ghost" size="xs" aria-label="Question précédente" :disabled="!c.canPrev" @click="emit('step', -1)" />
        <span class="num">Question {{ c.position }} sur {{ c.total }}</span>
        <span v-if="vm.batch && c.drafted" class="mark" data-draft-mark>Brouillon</span>
        <UButton icon="i-lucide-chevron-right" color="neutral" variant="ghost" size="xs" aria-label="Question suivante" :disabled="!c.canNext" @click="emit('step', 1)" />
        <span v-if="vm.mode.namesSessions" class="who"><NuxtLink :to="`/sessions/${q.from}`" class="from mono">{{ q.from }}</NuxtLink> · {{ ago(q.atMin) }}</span>
        <span v-else-if="c.version !== undefined" class="who" :data-old="c.outdated || undefined">Question du cadrage v{{ c.version }}<template v-if="c.outdated"> (cadrage courant : v{{ vm.framingVersion }})</template></span>
      </div>

      <div v-if="vm.batch" class="batch">
        <UButton :label="sendLabel(vm.pending.length)" icon="i-lucide-send" size="lg" class="send" data-send-answers :loading="vm.sendingBatch" :disabled="vm.sendingBatch || !vm.pending.length" @click="emit('sendBatch')" />
      </div>

      <p class="text">{{ q.text }}</p>
      <p v-if="q.context" class="ctx">{{ q.context }}</p>

      <div v-if="c.recommended" class="rec">
        <UButton size="lg" icon="i-lucide-sparkles" class="primary" :loading="c.sendingAnswer" :disabled="vm.busy" :aria-pressed="vm.batch ? c.draft?.optionId === c.recommended.id : undefined" @click="emit('pick', c.recommended)">
          <span class="ol"><span>{{ c.recommended.label }}</span><span v-if="c.recommended.hint" class="hint">{{ c.recommended.hint }}</span></span>
          <template #trailing><span class="tag">Recommandé</span><UKbd value="1" /></template>
        </UButton>
        <p class="why">{{ q.recommendation!.why }}</p>
      </div>

      <div class="opts" role="group" :aria-label="`Réponses à : ${q.text}`">
        <UButton v-for="{ option: o, key } in c.others" :key="o.id" color="neutral" variant="outline" size="lg" :disabled="vm.busy" :aria-pressed="vm.batch ? c.draft?.optionId === o.id : undefined" @click="emit('pick', o)">
          <UKbd>{{ key }}</UKbd>
          <span class="ol"><span>{{ o.label }}</span><span v-if="o.hint" class="hint">{{ o.hint }}</span><span v-if="o.origin === 'discussion'" class="hint">issue de la discussion</span></span>
        </UButton>
      </div>

      <form class="ask" @submit.prevent="emit('sendFree')">
        <UInput v-model="free" icon="i-lucide-pencil-line" placeholder="Ou répondre autrement…" aria-label="Répondre en texte libre" class="grow" :disabled="vm.busy" />
        <UButton type="submit" :label="vm.batch ? 'Garder' : 'Répondre'" color="neutral" variant="ghost" :icon="vm.batch ? 'i-lucide-pencil-line' : 'i-lucide-send'" :disabled="!free.trim() || vm.busy" />
      </form>

      <p v-if="vm.batch && c.draftLabel" class="draft" data-draft-line><UIcon name="i-lucide-pencil-line" class="ic" /><span class="dt">Brouillon : <b>{{ c.draftLabel }}</b></span><UButton label="Retirer" size="xs" color="neutral" variant="ghost" :disabled="vm.busy" @click="emit('dropDraft')" /></p>

      <p v-if="vm.busy" class="note" role="status"><UIcon name="i-lucide-loader-circle" class="ic spin" />{{ vm.sendingBatch ? "Envoi des réponses…" : "Envoi de la réponse…" }}</p>
      <p v-else-if="vm.batch" class="note">Tes choix restent en brouillon jusqu'à l'envoi : l'orchestrateur recadre une fois avec toutes tes réponses.</p>
      <p v-else-if="vm.mode.answerReframes" class="note">Sans réponse, la recommandation fait foi. Ta réponse part à AIOps, qui recadre la carte : attends ce recadrage pour trancher.</p>
      <p v-if="err" class="err" role="alert"><UIcon name="i-lucide-circle-alert" class="ic" />{{ err }}</p>

      <div class="clar">
        <ol v-if="c.turns.length" class="thread" aria-label="Précisions">
          <li v-for="(t, i) in c.turns" :key="i" :data-from="t.from">
            <span class="by">{{ t.from === "human" ? "Toi" : vm.mode.namesSessions ? q.from : "Agent" }}</span>
            <p>{{ t.text }}</p>
          </li>
          <li v-if="c.waiting && !c.stalled" class="typing" data-from="agent" role="status"><span class="by">{{ vm.mode.namesSessions ? q.from : "Agent" }}</span><p><UIcon name="i-lucide-loader-circle" class="ic spin" />{{ c.sendingAsk ? "envoi…" : "l'agent répond…" }}</p></li>
          <li v-else-if="c.stalled" class="typing" data-from="agent" role="status"><span class="by">Agent</span><p>Pas de réponse après 90 s. La demande est journalisée ; tu peux réessayer ou trancher sans.</p></li>
        </ol>
        <form v-if="vm.canClarify" class="ask" @submit.prevent="emit('sendAsk')">
          <UInput v-model="ask" icon="i-lucide-message-circle-question-mark" :placeholder="c.turns.length ? 'Une autre précision…' : 'Demander une précision…'" aria-label="Demander une précision" class="grow" :disabled="c.waiting && !c.stalled" />
          <UButton type="submit" label="Demander" color="neutral" variant="ghost" icon="i-lucide-corner-down-left" :disabled="!ask.trim() || (c.waiting && !c.stalled)" />
        </form>
        <p v-else class="note">Ce cœur ne répond pas aux demandes de précision : il n'a pas de session de lecture pour cela.</p>
      </div>
    </section>

    <section v-if="vm.lapsed.length" class="done" aria-labelledby="ql">
      <p id="ql" class="tog static">Restées sans réponse ({{ vm.lapsed.length }}) · carte {{ vm.closed ? "close" : "arrêtée" }}</p>
      <ul class="dl"><li v-for="x in vm.lapsed" :key="x.id" class="d"><p class="dq">{{ x.text }}</p><p class="ans"><span class="when">La recommandation faisait foi.</span></p></li></ul>
    </section>

    <section v-if="vm.done.length" class="done" aria-labelledby="qd">
      <button id="qd" type="button" class="tog" :aria-expanded="showDone" @click="showDone = !showDone">
        <UIcon :name="showDone ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" class="ic" />Répondues ({{ vm.done.length }})
      </button>
      <ul v-if="showDone" class="dl">
        <li v-for="x in vm.done" :key="x.id" class="d">
          <p class="dq">{{ x.text }}</p>
          <p class="ans"><UIcon name="i-lucide-corner-down-right" class="ic" /><b>{{ answerLabel(x) }}</b><span class="when">{{ vm.mode.namesSessions ? `${x.from} · ` : "" }}{{ ago(x.answer!.atMin) }}</span>
            <UButton v-if="x.turns?.length" :label="`${x.turns.length} échange${x.turns.length > 1 ? 's' : ''}`" size="xs" color="neutral" variant="ghost" :trailing-icon="openThreads.has(x.id) ? 'i-lucide-chevron-up' : 'i-lucide-chevron-down'" :aria-expanded="openThreads.has(x.id)" @click="toggle(x.id)" /></p>
          <ol v-if="openThreads.has(x.id)" class="thread">
            <li v-for="(t, i) in x.turns" :key="i" :data-from="t.from"><span class="by">{{ t.from === "human" ? "Toi" : vm.mode.namesSessions ? x.from : "Agent" }}</span><p>{{ t.text }}</p></li>
          </ol>
        </li>
      </ul>
    </section>
  </div>
</template>

<style scoped>
.pane { display: flex; flex-direction: column; gap: 32px; max-width: 780px; }
.ic { width: 15px; height: 15px; flex: none; color: var(--sk-ink3); } .ic.ok { color: var(--sk-ok); width: 18px; height: 18px; }
.spin { animation: sp 1s linear infinite; } @keyframes sp { to { transform: rotate(360deg); } }
.clear { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 8px;font-size: 15px; font-weight: 500; padding: 18px 0; }
.mute { color: var(--sk-ink3); font-weight: 400; font-size: 13.5px; }
.q { display: flex; flex-direction: column; gap: 12px; }
.stepper { display: flex; flex-wrap: wrap; align-items: center; gap: 4px; font-size: 12.5px; color: var(--sk-ink2); margin-left: -6px; }
.stepper .num { padding: 0 4px; }
.mark { font-size: 11px; font-weight: 600; padding: 1px 8px; border-radius: 99px; color: var(--sk-accent); background: color-mix(in oklab, var(--sk-accent) 14%, var(--sk-surface)); }
.batch { display: flex; }
.send { width: 100%; justify-content: center; }
@media (min-width: 640px) { .send { width: auto; } }
.draft { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-ink2); max-width: 560px; }
.draft .dt { min-width: 0; overflow-wrap: anywhere; }
.primary[aria-pressed="true"], .opts :deep([aria-pressed="true"]) { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.who { margin-left: 12px; color: var(--sk-ink3); }
.from { color: var(--sk-accent); text-decoration: none; font-weight: 600; } .from:hover { text-decoration: underline; }
.from:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.text { margin: 4px 0 0; font-size: 19px; line-height: 1.35; font-weight: 600; max-width: 62ch; text-wrap: balance; }
.ctx { margin: 0; font-size: 14px; line-height: 1.55; color: var(--sk-ink2); max-width: 68ch; }
.rec { display: flex; flex-direction: column; align-items: flex-start; gap: 8px; margin-top: 6px; }
.primary { justify-content: flex-start; text-align: left; }
.tag { font-size: 11px; font-weight: 600; padding: 1px 7px; border-radius: 99px; background: color-mix(in oklab, currentColor 18%, transparent); }
.why { margin: 0; font-size: 13.5px; line-height: 1.5; color: var(--sk-ink2); max-width: 62ch; }
.opts { display: flex; flex-wrap: wrap; gap: 8px; }
.ol { display: flex; flex-direction: column; align-items: flex-start; line-height: 1.25; text-align: left; }
.hint { font-size: 11.5px; opacity: .75; font-weight: 400; }
.clar { display: flex; flex-direction: column; gap: 12px; margin-top: 10px; padding-top: 16px; border-top: 1px solid var(--sk-line); }
.thread { margin: 0; padding: 0; list-style: none; display: flex; flex-direction: column; gap: 8px; }
.thread li { display: flex; flex-direction: column; gap: 2px; max-width: 80%; padding: 8px 12px; border-radius: var(--sk-radius); background: var(--sk-sunk); }
.thread li[data-from="human"] { align-self: flex-end; background: color-mix(in oklab, var(--sk-accent) 14%, var(--sk-surface)); }
.thread .by { font-size: 11.5px; color: var(--sk-ink3); font-weight: 600; }
.thread p { margin: 0; font-size: 13.5px; line-height: 1.5; display: flex; align-items: center; gap: 6px; }
.typing p { color: var(--sk-ink3); font-style: italic; }
.note { margin: 0; font-size: 12.5px; line-height: 1.5; color: var(--sk-ink3); max-width: 64ch; display: flex; align-items: center; gap: 6px; }
.err { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-bad); }
.who[data-old] { color: var(--sk-warn); }
.tog.static { cursor: default; margin: 0; }
.ask { display: flex; gap: 8px; align-items: center; max-width: 560px; } .grow { flex: 1; }
.done { border-top: 1px solid var(--sk-line); padding-top: 14px; }
.tog { display: flex; align-items: center; gap: 6px; background: none; border: 0; padding: 2px 0; font: 600 13px var(--sk-font-ui); color: var(--sk-ink2); cursor: pointer; }
.tog:hover { color: var(--sk-ink); } .tog:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.dl { margin: 8px 0 0; padding: 0; list-style: none; }
.d { padding: 10px 0; border-top: 1px solid var(--sk-line); display: flex; flex-direction: column; gap: 4px; }
.dq { margin: 0; font-size: 13.5px; color: var(--sk-ink2); }
.ans { margin: 0; display: flex; flex-wrap: wrap; align-items: center; gap: 8px; font-size: 13.5px; } .when { color: var(--sk-ink3); font-size: 12.5px; }
</style>
