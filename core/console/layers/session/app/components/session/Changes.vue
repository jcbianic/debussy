<script setup lang="ts">
// Ce que la session a changé : les fichiers, leurs lignes ajoutées et retirées, le run qui les a touchés en dernier ; un fichier se déplie
// en son diff.
import type { ChangeView } from "../../utils/sessions";

defineProps<{ changes: ChangeView[] }>();
</script>

<template>
  <ul class="sess-changes" role="list" data-test="changes">
    <li v-for="c in changes" :key="c.path">
      <BaseDisclosure dense data-test="change">
        <template #label>
          <span class="sess-changes__name"><b>{{ splitPath(c.path).name }}</b><small class="mono">{{ splitPath(c.path).dir }}</small></span>
          <span class="sess-changes__n num"><i class="sess-add">+{{ c.added }}</i> <i class="sess-del">−{{ c.removed }}</i></span>
          <span class="sess-changes__run">run {{ c.run }}</span>
        </template>
        <BaseDiff :lines="c.diff" />
      </BaseDisclosure>
    </li>
  </ul>
</template>
