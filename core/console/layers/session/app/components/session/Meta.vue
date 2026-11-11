<script setup lang="ts">
// Under the title: what identifies the session (ID, owner and who asked for it if different, who speaks in it, thread). The rest (folder, model, cost) is in the rail.
// Who speaks is its agent's persona (name and function) when an agent owns it, else its role.
import type { SessionView } from "../../utils/sessions";
import type { Persona } from "~/utils/persona";

defineProps<{ session: SessionView; persona?: Persona | null }>();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseShortId :id="session.id" full data-test="id" />
    <span>owner {{ session.owner_name }}</span>
    <span v-if="session.requester !== session.owner">demandée par {{ session.requester_name }}</span>
    <span v-if="persona">{{ persona.name }}<template v-if="persona.function"> · {{ persona.function }}</template></span>
    <span v-else-if="session.role">rôle {{ session.role }}</span>
    <span>fil {{ session.thread || "—" }}</span>
  </BaseMeta>
</template>
