<script setup lang="ts">
// Under the title: what identifies the session (ID, owner and who asked for it if different, role, thread). The rest (folder, model, cost) is in the rail.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseShortId :id="session.id" full data-test="id" />
    <span>owner {{ session.owner_name }}</span>
    <span v-if="session.requester !== session.owner">demandée par {{ session.requester_name }}</span>
    <span v-if="session.role">rôle {{ session.role }}</span>
    <span>fil {{ session.thread || "—" }}</span>
  </BaseMeta>
</template>
