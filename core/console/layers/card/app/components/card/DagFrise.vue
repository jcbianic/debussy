<script setup lang="ts">
import type { CardDagBoxView } from "../../utils/dag";

const props = defineProps<{ boxes: readonly CardDagBoxView[]; current?: string }>();
const levels = computed(() => cardDagLevels(props.boxes));
</script>

<template>
  <div class="card-dag__strip" aria-hidden="true" data-test="card-dag-strip">
    <span v-for="(ids, l) in levels" :key="l" class="card-dag__lv"><i v-for="b in ids" :key="b.id" :data-state="b.state" :data-current="b.id === current || undefined" /></span>
  </div>
</template>
