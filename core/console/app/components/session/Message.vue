<script setup lang="ts">
// Une entrée de l'échange : un message (envoyé, ou en attente) ou le résultat d'un run.
defineProps<{ entry: Entry }>();
</script>

<template>
  <li class="sess-msg" :data-kind="entry.kind">
    <div class="sess-msg__head">{{ entry.who }} · {{ shortTime(entry.at) }}<template v-if="entry.state === 'pending'"> · en attente</template></div>
    <div class="sess-msg__body">{{ entry.body }}</div>
  </li>
</template>
