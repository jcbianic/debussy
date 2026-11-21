<script setup lang="ts">
// The panel of a job: its facts (command, where it ran, who asked, how it ended, its peak, how long it waited and ran, the time it has left
// if it runs) and what it wrote, in a window over its end (a banner says when the beginning is not shown, with a link to the whole file).
// « Suivre la fin » is ticked for a job that runs: the output scrolls down at each new text and unticks itself when the reader scrolls up.
// Presenter: the job and its output come in (the page reads them); × goes out. The follow is its own, on its own DOM.
import type { QueueJob } from "../../utils/queue";

const props = defineProps<{ job: QueueJob; text: string; failed: boolean; truncated: boolean; now: number }>();
const emit = defineEmits<{ close: [] }>();

const running = computed(() => props.job.state === "running");
const following = ref(running.value);
const output = ref<HTMLElement | null>(null);
const down = () => { if (output.value) output.value.scrollTop = output.value.scrollHeight; };
watch(() => props.job.id, () => { following.value = running.value; });
watch(running, (now) => { if (!now) following.value = false; });
watch(() => props.text, () => { if (following.value) down(); }, { flush: "post" });
watch(following, (on) => { if (on) down(); }, { flush: "post" });
onMounted(() => { if (following.value) down(); });
const scrolled = () => {
  const el = output.value;
  if (el && following.value && el.scrollHeight - el.scrollTop - el.clientHeight > 8) following.value = false;  // the reader went up
};
</script>

<template>
  <aside class="queue-result" data-test="queue-result" aria-label="Le job choisi">
    <header class="queue-result__head">
      <h2>Job {{ job.id }} <BasePill :tone="queueTone(job)" data-test="queue-ended">{{ queueEnded(job) }}</BasePill></h2>
      <button class="queue-result__close" type="button" aria-label="Fermer" data-test="queue-result-close" @click="emit('close')">×</button>
    </header>
    <dl class="facts" data-test="queue-result-facts">
      <dt>Commande</dt><dd><code class="queue-command">{{ job.command }}</code></dd>
      <dt>Répertoire</dt><dd class="mono">{{ job.cwd }}</dd>
      <dt>Pour</dt><dd><QueueWho :job="job" /></dd>
      <dt>Pic</dt><dd class="num">{{ queuePeak(job) }}</dd>
      <dt>Attente</dt><dd class="num" data-test="queue-waited">{{ queueWaited(job, now) }}</dd>
      <dt>Exécution</dt><dd class="num" data-test="queue-ran">{{ queueRan(job, now) }}</dd>
      <template v-if="running"><dt>Délai</dt><dd class="num" data-test="queue-left">{{ queueRemaining(job, now) }}</dd></template>
    </dl>
    <div class="queue-result__bar">
      <h3>Sortie</h3>
      <BaseCheck v-if="running" v-model="following" data-test="queue-follow">Suivre la fin</BaseCheck>
      <a :href="queueRawUrl(job.id)" target="_blank" rel="noopener" data-test="queue-raw">Fichier brut</a>
    </div>
    <BaseNotice v-if="truncated" tone="warn" icon="i-lucide-scissors" data-test="queue-output-cut">Début tronqué : seule la fin de la sortie est montrée. Le fichier brut la donne en entier.</BaseNotice>
    <BaseNotice v-if="failed" tone="warn" icon="i-lucide-file-x" data-test="queue-output-failed">La sortie de ce job ne se lit pas (son fichier n'est plus là ?).</BaseNotice>
    <BaseEmpty v-else-if="!text" data-test="queue-output-empty">{{ job.state === "queued" ? "Il n'a pas commencé." : "Rien d'écrit pour l'instant." }}</BaseEmpty>
    <pre v-else ref="output" class="queue-output" tabindex="0" data-test="queue-output-text" @scroll.passive="scrolled">{{ text }}</pre>
  </aside>
</template>
