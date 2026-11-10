<script setup lang="ts">
// A lane's facts under its title: its type and its state (as its board names them), where it lands (a lane leads to its page), its
// branch, named when it was opened, and when it was archived, if it was. Presenter: it takes the lane's detail, it draws it.
import type { LaneDetail } from "../../utils/lanes";

defineProps<{ detail: LaneDetail }>();
</script>

<template>
  <BaseMeta class="num" data-test="lane-meta">
    <span>lane {{ detail.lane.id }}</span>
    <span>board {{ detail.lane.board }}</span>
    <span data-test="lane-type">{{ detail.type?.label || detail.lane.type }}</span>
    <BasePill data-test="lane-state">{{ detail.lane.state_label }}</BasePill>
    <span data-test="lane-lands">
      atterrit dans
      <NuxtLink v-if="detail.lane.destination" :to="lanePath({ board: detail.lane.board, id: detail.lane.destination })" class="lane-link">{{ laneLandsText(detail.lane) }}</NuxtLink>
      <template v-else>{{ laneLandsText(detail.lane) }}</template>
    </span>
    <span data-test="lane-branch">branche <code>{{ detail.lane.branch }}</code></span>
    <span v-if="detail.lane.archived_at" data-test="lane-archived">archivée {{ shortTime(detail.lane.archived_at) }}</span>
  </BaseMeta>
</template>
