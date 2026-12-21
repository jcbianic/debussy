<script setup lang="ts">
// the id is copied, never read; the role, an agent's id, is never drawn
import type { SessionView } from "../../utils/sessions";
import type { Persona } from "~/utils/persona";
import { harnessShown } from "../../../../../app/utils/provider.ts";

defineProps<{ session: SessionView; persona?: Persona | null }>();
defineEmits<{ copy: [id: string] }>();
const label = useLabel();
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseCopyId :id="session.id" @copy="(id) => $emit('copy', id)" />
    <span>{{ $t('session.meta.owner', { name: session.owner_name }) }}</span>
    <span v-if="session.requester !== session.owner">{{ $t('session.meta.requester', { name: session.requester_name }) }}</span>
    <span v-if="persona">{{ persona.name }}<BaseRole :title="persona.title" :description="persona.description" /></span>
    <span>{{ $t('session.meta.thread', { thread: session.thread || "—" }) }}</span>
    <span data-test="harness">{{ label(harnessShown(session.harness).label) }}</span>
  </BaseMeta>
</template>
