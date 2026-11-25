<script setup lang="ts">
// The persona of an agent, chosen among those of the instance (ADR 0096): the current one, the free ones and « None »; a persona another agent plays is
// shown dimmed with that agent's name and is not chosen. Presenter: the page casts (one line of `cast.toml`), creates and edits (PersonaForm).
import type { PersonaView } from "../../utils/assignments";

const props = defineProps<{ agent: string; personas: PersonaView[]; current: string; busy?: boolean; error?: string }>();
defineEmits<{ cast: [word: string]; create: []; edit: [word: string] }>();
const heldElsewhere = (p: PersonaView) => !!p.agent && p.agent !== props.agent;
</script>

<template>
  <div class="agent-persona-pick" data-test="persona-pick">
    <ul class="agent-persona-pick">
      <li class="agent-persona-pick__row" :data-current="!current ? '' : undefined">
        <UButton type="button" size="xs" color="neutral" variant="ghost" :disabled="busy || !current" :label="$t('agent.persona.none')" data-test="persona-none" @click="$emit('cast', '')" />
      </li>
      <li v-for="p in personas" :key="p.word" class="agent-persona-pick__row" :data-current="p.word === current ? '' : undefined" :data-held="heldElsewhere(p) ? '' : undefined" :data-test="`persona-${p.word}`">
        <UButton type="button" size="xs" color="neutral" variant="ghost" :disabled="busy || heldElsewhere(p) || p.word === current" data-test="persona-choose" @click="$emit('cast', p.word)">
          <b>{{ p.name }}</b>
        </UButton>
        <small v-if="p.word === current">{{ $t("agent.persona.current") }}</small>
        <small v-else-if="heldElsewhere(p)" data-test="persona-held">{{ $t("agent.persona.heldBy", { name: p.agent_name }) }}</small>
        <small v-else>{{ $t("agent.persona.free") }}</small>
        <UButton type="button" size="xs" color="neutral" variant="ghost" icon="i-lucide-pen-line" :aria-label="$t('agent.persona.edit')" :disabled="busy" data-test="persona-edit" @click="$emit('edit', p.word)" />
      </li>
    </ul>
    <BaseNotice v-if="error" tone="bad" data-test="persona-error">{{ error }}</BaseNotice>
    <UButton type="button" size="xs" color="neutral" variant="ghost" icon="i-lucide-plus" :label="$t('agent.persona.create')" :disabled="busy" data-test="persona-create" @click="$emit('create')" />
  </div>
</template>
