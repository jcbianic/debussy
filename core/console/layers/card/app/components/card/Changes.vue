<script setup lang="ts">
// What a card's sessions changed: each file with its lines added and removed, the session and the run that touched it; a file unfolds
// into its diff. Nothing read yet says so, and so does a failed read.
import type { CardChange } from "../../utils/cards";

defineProps<{ files: readonly CardChange[] | null; busy?: boolean; failure?: string }>();
</script>

<template>
  <div class="card-changes" data-test="card-changes">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-unplug">{{ failure }}</BaseNotice>
    <BaseEmpty v-else-if="!files">{{ busy ? "Lecture du diff…" : "Le diff n'est pas lu." }}</BaseEmpty>
    <BaseEmpty v-else-if="!files.length">Aucune session de la carte n'a encore modifié de fichier.</BaseEmpty>
    <ul v-else role="list">
      <li v-for="c in files" :key="`${c.session}:${c.path}`">
        <BaseDisclosure dense data-test="card-change">
          <template #label>
            <span class="card-changes__name"><b>{{ cardFileName(c.path).name }}</b><small class="mono">{{ cardFileName(c.path).dir }}</small></span>
            <span class="card-changes__n num"><i class="card-add">+{{ c.added }}</i> <i class="card-del">−{{ c.removed }}</i></span>
            <span class="card-changes__by">{{ c.session_name }} · run {{ c.run }}</span>
          </template>
          <BaseDiff :lines="c.diff" />
        </BaseDisclosure>
      </li>
    </ul>
  </div>
</template>
