<script setup lang="ts">
// Under the title: what identifies the session (its id, copied and never read: `copy`, owner and who asked for it if different, who speaks in it, thread). The rest (folder, model, cost) is in the rail.
// Who speaks is its agent's persona (its name) when an agent owns it, else its role.
import type { SessionView } from "../../utils/sessions";
import type { Persona } from "~/utils/persona";

defineProps<{ session: SessionView; persona?: Persona | null }>();
defineEmits<{ copy: [id: string] }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseCopyId :id="session.id" @copy="(id) => $emit('copy', id)" />
    <span>owner {{ session.owner_name }}</span>
    <span v-if="session.requester !== session.owner">demandée par {{ session.requester_name }}</span>
    <span v-if="persona">{{ persona.name }}</span>
    <span v-else-if="session.role">rôle {{ session.role }}</span>
    <span>fil {{ session.thread || "—" }}</span>
  </BaseMeta>
</template>
