<script setup lang="ts">
// The panel of a question put from the walkthrough (card 548): a slide-over without a veil, so that the step stays readable beside it. Its head says who is asked (`agents`, a native select of
// name and role; the choice is `agent`) and whether the choice is kept for the next questions; its body is the conversation of that agent about the card, which the Session layer's region reads
// and writes to (one region per agent, remounted when the choice changes, so that its draft and its prefill are the same agent's; `send` is the owner's route: the card's `converse`); `prefill` is the address the field begins with. Presents only: the region acts.
const { t } = useI18n();
const props = defineProps<{ card: string; agents: readonly { id: string; name: string; title: string }[]; agent: string; kept: boolean; session: string; prefill: string; send: (text: string) => Promise<unknown> }>();
const open = defineModel<boolean>("open", { required: true });
defineEmits<{ choose: [agent: string] }>();
const name = computed(() => props.agents.find((a) => a.id === props.agent)?.name ?? "");
</script>

<template>
  <USlideover v-model:open="open" :overlay="false" :modal="false" :title="t('card.walkthrough.ask.open')" :ui="{ content: 'card-walk-ask', body: 'card-walk-ask__body' }">
    <template #body>
      <p class="card-walk-ask__to" data-test="walk-ask-to">
        <label>{{ t("card.walkthrough.ask.to") }}
          <select class="select" :value="agent" data-test="walk-ask-agent" @change="$emit('choose', ($event.target as HTMLSelectElement).value)">
            <option v-for="a in agents" :key="a.id" :value="a.id">{{ a.title ? `${a.name} · ${a.title}` : a.name }}</option>
          </select>
        </label>
        <small data-test="walk-ask-kept">{{ kept ? t("card.walkthrough.ask.kept") : t("card.walkthrough.ask.default") }}</small>
      </p>
      <SessionConversationRegion v-if="open && agent" :key="agent" :session="session" :owner="`card-walk-ask:${card}:${agent}`" :send="(text) => send(text)" :composer="{ surface: 'card-agent', about: `card:${card}`, dataTest: 'walk-ask-tell', label: t('card.walkthrough.ask.label'), placeholder: t('card.walkthrough.ask.placeholder'), files: false, prefill }">
        <template #empty><BaseEmpty data-test="walk-ask-nothing">{{ t("card.walkthrough.ask.nothing", { agent: name }) }}</BaseEmpty></template>
      </SessionConversationRegion>
    </template>
  </USlideover>
</template>
