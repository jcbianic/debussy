<script setup lang="ts">
// the id is copied, never read; the role, an agent's id, is never drawn
import type { SessionView } from "../../utils/sessions";
import type { Persona } from "~/utils/persona";
import type { Owners } from "~/utils/owner";
import { harnessShown } from "../../../../../app/utils/provider.ts";

const props = defineProps<{ session: SessionView; persona?: Persona | null; owners?: Owners }>();
defineEmits<{ copy: [id: string] }>();
const label = useLabel();
const tongue = useTongue();
const owner = computed(() => sessionOwner(props.session, props.owners ?? {}, tongue.value));
</script>

<template>
  <BaseMeta class="num" data-test="meta">
    <BaseCopyId :id="session.id" @copy="(id) => $emit('copy', id)" />
    <span data-test="owner"><NuxtLink v-if="owner.to" :to="owner.to" class="meta__link">{{ owner.label }}</NuxtLink><template v-else>{{ owner.label }}</template></span>
    <span v-if="session.for_name">{{ $t('session.table.asked', { name: session.for_name }) }}</span>
    <span v-if="session.requester !== session.owner">{{ $t('session.meta.requester', { name: requesterShown(session.requester, session.requester_name, tongue) }) }}</span>
    <span v-if="persona && (!session.agent_name || persona.title)"><template v-if="!session.agent_name">{{ persona.name }}</template><BaseRole :title="persona.title" :description="persona.description" /></span>
    <span v-if="session.thread">{{ $t('session.meta.thread', { thread: session.thread }) }}</span>
    <span data-test="harness">{{ label(harnessShown(session.harness).label) }}</span>
  </BaseMeta>
</template>
