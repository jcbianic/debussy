<script setup lang="ts">
// A session's name, which leads to its page (by its id: `sessionPath`); « archivée » below if it is.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: SessionView }>();
</script>

<template>
  <span>
    <NuxtLink :to="sessionPath(session)" class="sess-link">{{ session.name }}</NuxtLink>
    <small v-if="session.archived" class="sess-tag">{{ $t('session.archived') }}</small>
  </span>
</template>
