<script setup lang="ts">
// Orchestrator: the Agents page (ADR 0091), one view with no choice of views: the team as a table, by department, a column per place, the cost
// last. Its only state is the place it is restricted to, kept in the address (`?place=`, shared with it, there after a reload). Read once: the gateway
// reads files for it. It alone speaks to the brick's composables; the agent/ components only show. « Converser » on an agent's badge opens its
// conversations in a panel (ADR 0050). The former `?view=` of its addresses (ADR 0042, D10) is not read: they all lead to this view.
import { agentRoster, rosterPlace, rosterQuery } from "../../utils/roster";

definePageMeta({ crumbs: [{ label: tk("agent.agents") }] });
const { t } = useI18n();
useHead({ title: () => t("agent.agents") });

const { ready, data, agents, error } = useAgentList();
await ready;
const route = useRoute();
const router = useRouter();
const roster = computed(() => (data.value ? agentRoster(data.value, rosterPlace(route.query)) : null));
const places = computed(() => [{ id: "", label: t("agent.roster.all") }, ...(roster.value?.places ?? []).map((p) => ({ id: p.scope, label: p.name }))]);
const choose = (place: string) => router.replace({ query: rosterQuery(route.query, place) });
const now = useNow();
const panel = useAgentTalkPanel();
const panelFace = computed(() => { const a = panel.detail.value?.agent; return a ? { id: a.id, name: a.name || a.id, has_face: !!a.face } : null; });   // « Converser » on an agent: its conversations in a panel, on the spot
</script>

<template>
  <AppPage>
    <template #title>{{ $t('agent.agents') }}</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span v-if="roster && agents.length" data-test="agents-counts">{{ $t('agent.roster.counts', roster.counts) }}</span><span v-else>{{ $t('agent.page.agentsMeta') }}</span></BaseMeta>
    </template>
    <template #actions>
      <BaseSegmented v-if="roster && roster.places.length" :model-value="roster.place" :options="places" :label="$t('agent.roster.placeLabel')" data-test="agents-place" @update:model-value="choose" />
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ $t('agent.page.gateway') }}</BaseNotice>
    <template v-else-if="roster">
      <BaseEmpty v-if="!agents.length">{{ $t('agent.page.noAgent') }}</BaseEmpty>
      <AgentRoster v-else :roster="roster" @talk="panel.show" />
    </template>

    <SessionTalk v-model:open="panel.open.value" v-model:message="panel.message.value" v-model:files="panel.files.value" :title="panel.title.value" :conversations="panel.conversations.value" :session="panel.session.value"
                 :persona="panelFace" :agent-to="panel.agent.value ? agentPath(panel.agent.value) : ''" :retitle-failure="panel.retitling.failure.value"
                 :selected="panel.selected.value" :fresh="panel.fresh.value" :chat="panel.chat.value" :now="now" :busy="panel.telling.busy.value || panel.retitling.busy.value" :failure="panel.telling.failure.value"
                 @tell="panel.tell" @pick="panel.pick" @begin="panel.begin" @retitle="panel.retitle" />
  </AppPage>
</template>
