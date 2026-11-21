<script setup lang="ts">
// What the chosen job wrote, its output and its errors together, as it is (read by the page when the job is chosen, when its state changes,
// and while it runs). Presenter.
import type { QueueJob } from "../../utils/queue";

const { t } = useI18n();
defineProps<{ job: QueueJob | undefined; text: string; failed: boolean }>();
</script>

<template>
  <section class="queue-section" data-test="queue-output">
    <h2>
      <i18n-t v-if="job" keypath="queue.outputOfJob" tag="span"><template #id>{{ job.id }}</template><template #command><code class="queue-command">{{ job.command }}</code></template></i18n-t>
      <template v-else>{{ t("queue.output") }}</template>
    </h2>
    <BaseEmpty v-if="!job" data-test="queue-output-none">{{ t("queue.chooseJob") }}</BaseEmpty>
    <BaseNotice v-else-if="failed" tone="warn" icon="i-lucide-file-x" data-test="queue-output-failed">{{ t("queue.outputFailed") }}</BaseNotice>
    <BaseEmpty v-else-if="!text" data-test="queue-output-empty">{{ job.state === "queued" ? t("queue.notStarted") : t("queue.nothingWritten") }}</BaseEmpty>
    <pre v-else class="queue-output" tabindex="0" data-test="queue-output-text">{{ text }}</pre>
  </section>
</template>
