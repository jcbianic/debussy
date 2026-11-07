<script setup lang="ts">
// Le présentateur de l'onglet Orchestration : un `vm` (utils/orchestrationView) en entrée, des gestes en sortie. Il garde le défilement du fil ;
// la conversation, le dock, l'envoi et les toasts sont dans composables/useOrchestrationOrchestrator.
import { awaitsRead, groupedWithPrevious, THREAD_MAX_LENGTH, type OrchestrationVM } from "~/utils/orchestrationView";

const props = defineProps<{ vm: OrchestrationVM }>();
const emit = defineEmits<{ submit: []; askPoint: []; openDock: [string] }>();
const text = defineModel<string>("text", { required: true });

const scroller = ref<HTMLElement>();
const stick = () => nextTick(() => scroller.value && (scroller.value.scrollTop = scroller.value.scrollHeight));
watch(() => props.vm.entries.length, stick, { immediate: true, flush: "post" });
onMounted(stick);
</script>

<template>
  <section v-if="vm.simulated" class="orch" aria-label="Conversation d'orchestration">
    <template v-if="vm.thread">
      <div class="bar">
        <p>Conversation avec l'orchestrateur de la tâche : ce que tu écris ici arrive à la session {{ vm.thread.agent }}.</p>
        <UButton icon="i-lucide-panel-right-open" label="Ouvrir dans le dock" variant="ghost" color="neutral" size="xs" @click="emit('openDock', vm.thread.id)" />
      </div>
      <div class="body"><ThreadView :thread-id="vm.thread.id" /></div>
    </template>
    <div v-else class="empty"><UIcon name="i-lucide-messages-square" class="size-6" /><p><b>Pas encore de conversation</b></p><p>Elle s'ouvre avec la première session de la tâche.</p></div>
  </section>

  <section v-else class="orch" aria-label="Fil de la tâche">
    <div class="bar"><p>{{ vm.canMessage ? L.card.thread.intro : L.card.thread.introReadOnly }}</p>
      <UButton v-if="vm.canAsk" icon="i-lucide-message-circle-question" label="Où en est-on ?" variant="ghost" color="neutral" size="xs" :loading="vm.asking" :disabled="vm.asking" @click="emit('askPoint')" />
    </div>
    <div class="body">
      <div ref="scroller" class="log" role="log" aria-live="polite" aria-label="Fil de la tâche">
        <p v-if="!vm.entries.length" class="none">Rien dans le fil pour l'instant.</p>
        <template v-for="(m, i) in vm.entries" :key="m.id">
          <p v-if="m.kind === 'event'" class="event"><span class="line" /><span class="et"><time class="num">{{ ago(m.atMin) }}</time> · {{ m.text }}</span><span class="line" /></p>
          <article v-else class="msg" :data-from="m.from" :data-grouped="groupedWithPrevious(vm.entries, i) || undefined">
            <header>
              <span class="who">{{ m.author }}</span>
              <span v-if="m.label" class="tag">{{ m.label }}</span>
              <time class="when num">{{ ago(m.atMin) }}</time>
            </header>
            <p class="txt">{{ m.text }}</p>
            <p v-if="m.consumedIteration !== undefined" class="read ok"><UIcon name="i-lucide-check-check" class="ic" />Pris en compte à l'itération {{ m.consumedIteration }}</p>
            <p v-else-if="awaitsRead(m, vm.canMessage)" class="read">Lu à la prochaine itération de build</p>
          </article>
        </template>
      </div>
      <form v-if="vm.composerOpen" class="composer" @submit.prevent="emit('submit')">
        <UTextarea v-model="text" :rows="2" autoresize :maxrows="8" class="w-full" :maxlength="THREAD_MAX_LENGTH" placeholder="Écrire sur cette tâche : lu à la prochaine itération de build…" aria-label="Message sur la tâche" @keydown.meta.enter.prevent="emit('submit')" @keydown.ctrl.enter.prevent="emit('submit')" />
        <p v-if="vm.err" class="err" role="alert"><UIcon name="i-lucide-circle-alert" class="ic" />{{ vm.err }}</p>
        <div class="send">
          <span class="hint">{{ vm.sending ? "envoi…" : "Consultatif : ne bloque ni ne relance rien" }}</span>
          <UButton type="submit" size="sm" icon="i-lucide-arrow-up" label="Envoyer" :loading="vm.sending" :disabled="!text.trim() || vm.sending"><template #trailing><UKbd value="meta" /><UKbd value="enter" /></template></UButton>
        </div>
      </form>
      <p v-else class="hint closed">{{ vm.closedNote }}</p>
    </div>
  </section>
</template>

<style scoped>
.orch { display: flex; flex-direction: column; gap: 10px; max-width: 860px; }
.bar { display: flex; align-items: center; justify-content: space-between; gap: 12px; }
.bar p { margin: 0; font-size: 13px; color: var(--sk-ink2); max-width: 70ch; line-height: 1.5; }
.body { height: 60vh; min-height: 360px; overflow-y: auto; border: 1px solid var(--sk-line); border-radius: var(--sk-radius); background: var(--sk-raised); padding: 12px 14px; display: flex; flex-direction: column; gap: 10px; }
.empty { display: flex; flex-direction: column; gap: 6px; padding: 28px 0; color: var(--sk-ink3); } .empty p { margin: 0; font-size: 13.5px; } .empty b { color: var(--sk-ink2); }
.log { flex: 1; min-height: 0; overflow-y: auto; display: flex; flex-direction: column; gap: 10px; padding: 2px 2px 6px; }
.none { margin: 0; color: var(--sk-ink3); font-size: 13.5px; }
.event { display: flex; align-items: center; gap: 10px; margin: 4px 0; font: 11.5px var(--sk-font-mono); color: var(--sk-ink3); }
.event .line { flex: 1; height: 1px; background: var(--sk-line); } .event .et { max-width: 70%; text-align: center; text-wrap: pretty; }
.msg { max-width: min(78ch, 82%); display: flex; flex-direction: column; gap: 3px; }
.msg[data-grouped] { margin-top: -6px; }
.msg header { display: flex; align-items: baseline; gap: 8px; font-size: 12px; }
.who { font-weight: 600; } .when { color: var(--sk-ink3); font-size: 11.5px; }
.tag { padding: 0 6px; border-radius: 99px; font: 600 10.5px/16px var(--sk-font-mono); letter-spacing: .04em; text-transform: uppercase; background: var(--sk-sunk); color: var(--sk-ink2); }
.txt { margin: 0; padding: 8px 12px; border-radius: var(--sk-radius); background: var(--sk-surface); border: 1px solid var(--sk-line); font-size: 14px; line-height: 1.5; white-space: pre-wrap; text-wrap: pretty; }
.msg[data-from="human"] { align-self: flex-end; align-items: flex-end; }
.msg[data-from="human"] .txt { background: color-mix(in oklab, var(--sk-accent) 12%, var(--sk-raised)); border-color: color-mix(in oklab, var(--sk-accent) 30%, var(--sk-line)); }
.read { margin: 0; font-size: 11.5px; color: var(--sk-ink3); display: flex; align-items: center; gap: 4px; } .read.ok { color: var(--sk-ok); }
.ic { width: 13px; height: 13px; flex: none; }
.composer { display: flex; flex-direction: column; gap: 8px; padding-top: 10px; border-top: 1px solid var(--sk-line); }
.send { display: flex; justify-content: space-between; align-items: center; gap: 8px; }
.hint { font-size: 11.5px; color: var(--sk-ink3); } .hint.closed { margin: 0; padding-top: 10px; border-top: 1px solid var(--sk-line); }
.err { margin: 0; display: flex; align-items: center; gap: 6px; font-size: 13px; color: var(--sk-bad); }
</style>
