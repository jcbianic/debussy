<script setup lang="ts">
// The column of the changed files, one row each, stacked: its name, its folder, its lines added and removed, and the number of comments
// queued on it. The open one is lit; a click chooses another (`select`, with the file's key).
import type { CardChange } from "../../utils/cards";

const { t } = useI18n();
defineProps<{ files: readonly CardChange[]; selected: CardChange | null; pending?: Readonly<Record<string, number>> }>();
const emit = defineEmits<{ select: [key: string] }>();
</script>

<template>
  <ul class="card-files" role="list" data-test="card-files">
    <li v-for="c in files" :key="cardChangeKey(c)">
      <button type="button" class="card-changed" :aria-current="c === selected || undefined" data-test="card-change" @click="emit('select', cardChangeKey(c))">
        <span class="card-changed__name"><b>{{ cardFileName(c.path).name }}</b><small class="mono">{{ cardFileName(c.path).dir }}</small></span>
        <span class="card-changed__n num"><i class="card-add">+{{ c.added }}</i> <i class="card-del">−{{ c.removed }}</i></span>
        <span v-if="pending?.[c.path]" class="card-changed__badge" :title="t('card.files.pending', { n: pending[c.path] })" data-test="card-change-pending">{{ pending[c.path] }}</span>
      </button>
    </li>
  </ul>
</template>
