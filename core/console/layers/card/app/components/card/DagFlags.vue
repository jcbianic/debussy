<script setup lang="ts">
import type { CardDagBoxView } from "../../utils/dag";

const tongue = useTongue();
defineProps<{ box: Pick<CardDagBoxView, "id" | "comments" | "fresh"> }>();
</script>

<template>
  <span class="card-dag__flags">
    <span v-if="box.comments" class="card-dag__com" :title="cardDagComments(box.comments, tongue)" :data-test="`card-dag-comments-${box.id}`"><UIcon name="i-lucide-message-square" class="icon-s" />{{ box.comments }}</span>
    <span v-if="box.fresh" class="card-dag__new" :data-test="`card-dag-fresh-${box.id}`">{{ tongue.label(CARD_DAG_FRESH[box.fresh]) }}</span>
  </span>
</template>
