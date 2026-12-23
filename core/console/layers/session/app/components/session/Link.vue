<script setup lang="ts">
// A session's label (else its name), cut by the CSS and whole in its title, which leads to its page (by its id: `sessionPath`); « archivée » below if it is.
import type { SessionView } from "../../utils/sessions";

defineProps<{ session: Pick<SessionView, "id" | "name" | "label" | "archived"> }>();
</script>

<template>
  <span>
    <NuxtLink :to="sessionPath(session)" class="sess-link" :title="session.label || session.name">{{ session.label || session.name }}</NuxtLink>
    <small v-if="session.archived" class="sess-tag">{{ $t('session.archived') }}</small>
  </span>
</template>
