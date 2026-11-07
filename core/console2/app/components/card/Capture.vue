<script setup lang="ts">
import type { Capture } from "~/data/types";

defineProps<{ capture: Capture }>();
const big = ref(false);
</script>

<template>
  <figure class="cap">
    <button type="button" class="term" :aria-label="`Agrandir la capture : ${capture.title}`" @click="big = true">
      <span class="tb"><span class="tt">{{ capture.title }}</span><UIcon name="i-lucide-maximize-2" class="ic" /></span>
      <pre class="mono">{{ capture.lines.join("\n") }}</pre>
    </button>
    <figcaption>{{ capture.caption }}<span v-if="capture.ref" class="ref mono"> · {{ capture.ref }}</span><span class="sim"> · capture simulée</span></figcaption>

    <UModal v-model:open="big" :title="capture.title" :description="capture.caption" :ui="{ content: 'max-w-4xl' }">
      <template #body>
        <div class="term big-term"><pre class="mono">{{ capture.lines.join("\n") }}</pre></div>
        <p class="legend">capture simulée<span v-if="capture.ref" class="mono"> · {{ capture.ref }}</span></p>
      </template>
    </UModal>
  </figure>
</template>

<style scoped>
.cap { margin: 0; min-width: 0; }
figcaption { margin-top: 6px; font-size: 12.5px; color: var(--sk-ink2); line-height: 1.45; max-width: 60ch; }
.ref { color: var(--sk-ink3); font-size: 11.5px; } .sim { color: var(--sk-ink3); }
.term { display: block; width: 100%; text-align: left; padding: 0; background: var(--sk-sunk); border: 1px solid var(--sk-line); border-radius: var(--sk-radius); overflow: hidden; color: var(--sk-ink); cursor: zoom-in; }
button.term:hover { border-color: var(--sk-accent); }
button.term:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 2px; }
.tb { display: flex; align-items: center; justify-content: space-between; gap: 8px; padding: 6px 12px; font-size: 11.5px; color: var(--sk-ink3); border-bottom: 1px solid var(--sk-line); background: var(--sk-surface); }
.ic { width: 13px; height: 13px; }
.term pre { margin: 0; padding: 12px 14px; font-size: 12px; line-height: 1.55; overflow-x: auto; max-height: 260px; white-space: pre; }
.big-term { cursor: default; } .big-term pre { max-height: 62vh; font-size: 13px; }
.legend { margin: 8px 0 0; font-size: 12px; color: var(--sk-ink3); }
</style>
