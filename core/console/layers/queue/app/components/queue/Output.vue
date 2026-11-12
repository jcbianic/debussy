<script setup lang="ts">
// What the chosen job wrote, its output and its errors together, as it is (read by the page when the job is chosen, when its state changes,
// and while it runs). Presenter.
import type { QueueJob } from "../../utils/queue";

defineProps<{ job: QueueJob | undefined; text: string; failed: boolean }>();
</script>

<template>
  <section class="queue-section" data-test="queue-output">
    <h2>Sortie<template v-if="job"> du job {{ job.id }} <code class="queue-command">{{ job.command }}</code></template></h2>
    <BaseEmpty v-if="!job" data-test="queue-output-none">Choisissez un job pour lire ce qu'il a écrit.</BaseEmpty>
    <BaseNotice v-else-if="failed" tone="warn" icon="i-lucide-file-x" data-test="queue-output-failed">La sortie de ce job ne se lit pas (son fichier n'est plus là ?).</BaseNotice>
    <BaseEmpty v-else-if="!text" data-test="queue-output-empty">{{ job.state === "queued" ? "Il n'a pas commencé." : "Rien d'écrit pour l'instant." }}</BaseEmpty>
    <pre v-else class="queue-output" tabindex="0" data-test="queue-output-text">{{ text }}</pre>
  </section>
</template>
