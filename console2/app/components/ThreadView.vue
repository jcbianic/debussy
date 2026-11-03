<script setup lang="ts">
import type { Message } from "~/data/types";
const props = defineProps<{ threadId: string; compact?: boolean }>();
const { thread: find, send, session: findSession, mailLive } = useConsole();
const thread = computed(() => find(props.threadId));
const session = computed(() => findSession(thread.value?.ref));
const isSession = computed(() => thread.value?.kind === "session");
// Un fil direct du courrier (vrai cœur) : l'envoi est une commande, son refus s'affiche, « actif » veut dire que l'agent répond.
const isMail = computed(() => thread.value?.kind === "direct" && mailLive.value);

const text = ref("");
// Sur une session, on choisit comment intervenir ; ailleurs, c'est un simple message.
const mode = ref<"message" | "intervention">("message");
watchEffect(() => { if (isSession.value && mode.value === "message") mode.value = "intervention"; });
const modes = [
  { label: "Au prochain tour", value: "intervention", icon: "i-lucide-corner-down-right" },
  { label: "Message", value: "message", icon: "i-lucide-message-square" },
];

const scroller = ref<HTMLElement>();
const stick = () => nextTick(() => scroller.value && (scroller.value.scrollTop = scroller.value.scrollHeight));
watch(() => thread.value?.messages.length, stick, { immediate: true, flush: "post" });
onMounted(stick);

const error = ref("");
watch(() => props.threadId, () => { error.value = ""; });
// Optimiste : le message part dans le fil et le champ se vide au geste ; si le cœur refuse, le message sort du fil et le texte revient (sans
// écraser ce qui a été tapé entre-temps).
async function submit() {
  if (!thread.value || !text.value.trim()) return;
  const draft = text.value;
  text.value = "";
  error.value = "";
  const failure = await send(thread.value.id, draft, isSession.value && mode.value === "intervention" ? "intervention" : "text");
  if (failure) { error.value = failure; if (!text.value) text.value = draft; }
}
const when = (m: Message) => ago(m.atMin);
const groupedAuthor = (i: number) => i > 0 && thread.value!.messages[i - 1]!.author === thread.value!.messages[i]!.author && thread.value!.messages[i]!.kind !== "event";
</script>

<template>
  <div v-if="thread" class="tv" :data-compact="compact || undefined">
    <div v-if="thread.state === 'waiting-you'" class="waiting" role="status">
      <UIcon name="i-lucide-hand" class="size-4" /> {{ thread.agent }} attend ta réponse
    </div>

    <div ref="scroller" class="log" role="log" aria-live="polite" :aria-label="`Messages : ${thread.title}`">
      <template v-for="(m, i) in thread.messages" :key="m.id">
        <p v-if="m.kind === 'event'" class="event"><span class="line" />{{ m.text }}<span class="line" /></p>

        <div v-else-if="m.kind === 'tool'" class="tool mono">
          <UIcon name="i-lucide-terminal" class="size-3.5" />
          <span><b>{{ m.tool?.name }}</b> {{ m.tool?.arg }}</span>
          <code v-if="m.tool?.result">{{ m.tool.result }}</code>
        </div>

        <article v-else class="msg" :data-from="m.from" :data-kind="m.kind ?? 'text'" :data-grouped="groupedAuthor(i) || undefined">
          <header v-if="!groupedAuthor(i)">
            <span class="who">{{ m.author }}</span>
            <span v-if="m.kind === 'verdict'" class="tag">verdict</span>
            <span v-else-if="m.kind === 'intervention'" class="tag">intervention</span>
            <time class="when num">{{ when(m) }}</time>
            <VoiceSpeak v-if="isMail && m.from === 'agent'" :thread="thread.id" :message="m.id" />
          </header>
          <p class="txt">{{ m.text }}</p>
        </article>
      </template>
      <p v-if="session?.state === 'running' || (isMail && thread.state === 'active')" class="typing" aria-hidden="true"><span /><span /><span /> {{ isMail ? L.mail.replying(thread.agent) : `${thread.agent} travaille` }}</p>
    </div>

    <form class="composer" @submit.prevent="submit">
      <div v-if="isSession" class="modes">
        <button v-for="o in modes" :key="o.value" type="button" :aria-pressed="mode === o.value" @click="mode = o.value as typeof mode">
          <UIcon :name="o.icon" class="size-3.5" />{{ o.label }}
        </button>
      </div>
      <UTextarea
        v-model="text" :rows="compact ? 2 : 3" autoresize :maxrows="8" class="w-full"
        :placeholder="isSession && mode === 'intervention' ? `Dire à ${thread.agent} ce qu'il doit changer, il le lira avant son prochain tour…` : `Écrire à ${thread.agent}…`"
        @keydown.meta.enter.prevent="submit" @keydown.ctrl.enter.prevent="submit"
      />
      <div class="send">
        <span class="hint"><VoiceMic v-model="text" />{{ isSession && mode === "intervention" ? "Injecté dans la session en cours" : "Envoyé à l'agent" }}</span>
        <UButton type="submit" size="sm" icon="i-lucide-arrow-up" :label="isSession && mode === 'intervention' ? 'Intervenir' : 'Envoyer'" :disabled="!text.trim()">
          <template #trailing><UKbd value="meta" /><UKbd value="enter" /></template>
        </UButton>
      </div>
      <p v-if="error" class="err" role="alert">{{ error }}</p>
    </form>
  </div>
</template>

<style scoped>
.tv { display: flex; flex-direction: column; min-height: 0; height: 100%; gap: 10px; }
.waiting { display: flex; align-items: center; gap: 8px; padding: 7px 10px; border-radius: var(--sk-radius); background: var(--sk-human-bg); color: var(--sk-human); font-size: 12.5px; font-weight: 600; }
.log { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; padding: 2px 2px 6px; }
[data-compact] .log { max-height: 300px; }
.event { display: flex; align-items: center; gap: 10px; margin: 6px 0; font: 11.5px var(--sk-font-mono); color: var(--sk-ink3); }
.event .line { flex: 1; height: 1px; background: var(--sk-line); }
.tool { display: grid; grid-template-columns: auto 1fr; gap: 2px 8px; align-items: baseline; margin-left: 6px; padding: 6px 10px; background: var(--sk-sunk); border-radius: var(--sk-radius); font-size: 12px; color: var(--sk-ink2); }
.tool code { grid-column: 2; color: var(--sk-ink3); white-space: pre-wrap; word-break: break-word; }
.msg { max-width: min(78ch, 80%); display: flex; flex-direction: column; gap: 3px; }
.msg[data-grouped] { margin-top: -6px; }
.msg header { display: flex; align-items: baseline; gap: 8px; font-size: 12px; }
.who { font-weight: 600; }
.when { color: var(--sk-ink3); font-size: 11.5px; }
.tag { padding: 0 6px; border-radius: 99px; font: 600 10.5px/16px var(--sk-font-mono); letter-spacing: .04em; text-transform: uppercase; background: var(--sk-accent); color: var(--sk-on-accent); }
.txt { margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: var(--sk-raised); border: 1px solid var(--sk-line); font-size: 14px; line-height: 1.5; white-space: pre-wrap; text-wrap: pretty; }
.msg[data-from="human"] { align-self: flex-end; align-items: flex-end; }
.msg[data-from="human"] .txt { background: color-mix(in oklab, var(--sk-accent) 12%, var(--sk-raised)); border-color: color-mix(in oklab, var(--sk-accent) 30%, var(--sk-line)); }
.msg[data-kind="intervention"] .txt { border-style: dashed; border-color: var(--sk-accent); }
.msg[data-kind="verdict"] .txt { font-weight: 600; }
.typing { display: flex; align-items: center; gap: 4px; margin: 0; font-size: 12px; color: var(--sk-ink3); }
.typing span { width: 4px; height: 4px; border-radius: 99px; background: currentColor; animation: dot 1.2s infinite; }
.typing span:nth-child(2) { animation-delay: .15s; } .typing span:nth-child(3) { animation-delay: .3s; margin-right: 4px; }
@keyframes dot { 0%, 60%, 100% { opacity: .25; transform: none; } 30% { opacity: 1; transform: translateY(-2px); } }
.composer { display: flex; flex-direction: column; gap: 8px; padding-top: 10px; border-top: 1px solid var(--sk-line); }
.modes { display: inline-flex; align-self: flex-start; padding: 2px; border-radius: 99px; background: var(--sk-sunk); }
.modes button { display: inline-flex; align-items: center; gap: 5px; padding: 3px 10px; border: 0; border-radius: 99px; background: none; color: var(--sk-ink2); font: inherit; font-size: 12px; cursor: pointer; }
.modes button[aria-pressed="true"] { background: var(--sk-raised); color: var(--sk-ink); font-weight: 600; box-shadow: 0 1px 2px rgb(0 0 0 / .12); }
.send { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.hint { display: inline-flex; align-items: center; gap: 8px; font-size: 11.5px; color: var(--sk-ink3); }
.err { margin: 0; font-size: 12.5px; color: var(--sk-bad, #b3261e); }
html[data-skin="partition"] .txt { font-family: var(--sk-font-display); font-size: 15.5px; }
</style>
