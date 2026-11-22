<script setup lang="ts">
// Who a job is for: the name the brick kept at its deposit, then its places (the agent, then « card · board ») each a link to its page when
// its kind has one. A click on a link is the link's: it does not choose the row it sits in.
// Presenter: the job comes in; nothing goes out.
import type { QueueJob } from "../../utils/queue";

defineProps<{ job: Pick<QueueJob, "owner_name" | "owner_where"> }>();
</script>

<template>
  <span class="queue-owner" data-test="queue-owner">
    <template v-if="job.owner_where.length">
      <template v-for="(place, i) in job.owner_where" :key="place.key">
        <span v-if="i" aria-hidden="true">{{ job.owner_where[i - 1]!.key.startsWith("agent:") ? " " : " · " }}</span>
        <NuxtLink v-if="queuePlacePath(place.key, agentPath)" :to="queuePlacePath(place.key, agentPath)!" @click.stop>{{ place.name }}</NuxtLink>
        <template v-else>{{ place.name }}</template>
      </template>
    </template>
    <template v-else>{{ job.owner_name }}</template>
  </span>
</template>
