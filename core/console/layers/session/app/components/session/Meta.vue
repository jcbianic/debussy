<script setup lang="ts">
// Under the title: what identifies the session (ID, owner and who asked for it if different, who speaks in it, thread). The rest (folder, model, cost) is in the rail.
// Who speaks is its agent's persona (its name) when an agent owns it, else its role.
import type { SessionView } from "../../utils/sessions";
import type { Persona } from "~/utils/persona";

defineProps<{ session: SessionView; persona?: Persona | null }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseShortId :id="session.id" full data-test="id" />
    <span>{{ $t('session.meta.owner', { name: session.owner_name }) }}</span>
    <span v-if="session.requester !== session.owner">{{ $t('session.meta.requester', { name: session.requester_name }) }}</span>
    <span v-if="persona">{{ persona.name }}</span>
    <span v-else-if="session.role">{{ $t('session.meta.role', { role: session.role }) }}</span>
    <span>{{ $t('session.meta.thread', { thread: session.thread || "—" }) }}</span>
  </BaseMeta>
</template>
