<script setup lang="ts">
// Orchestrator: the Agents page (ADR 0091), one view with no choice of views: the team as a table, by department, a column per place, the cost
// last. Its state is the place it is restricted to and the order of its table, kept in the address (`?place=`, `?sort=&asc=1`, shared with it, there after a reload). Read once: the gateway
// reads files for it. It alone speaks to the brick's composables; the agent/ components only show. « Converser » on an agent's badge opens its
// conversations in a panel (ADR 0050). The former `?view=` of its addresses (ADR 0042, D10) is not read: they all lead to this view.
import { agentRoster, nextRosterSort, rosterQuery, rosterState, type RosterState } from "../../utils/roster";

definePageMeta({ crumbs: [{ label: tk("agent.agents") }] });
const { t } = useI18n();
useHead({ title: () => t("agent.agents") });

const { ready, data, agents, error } = useAgentList();
await ready;
const route = useRoute();
const router = useRouter();
const roster = computed(() => (data.value ? agentRoster(data.value, rosterState(route.query)) : null));
const places = computed(() => [{ id: "", label: t("agent.roster.all") }, ...(roster.value?.places ?? []).map((p) => ({ id: p.scope, label: p.name }))]);
const show = (state: RosterState) => router.replace({ query: rosterQuery(route.query, state) });
const choose = (place: string) => show({ place, sort: roster.value!.sort });   // the place keeps the order in effect, and the order keeps the place
const sortBy = (key: string) => show({ place: roster.value!.place, sort: nextRosterSort(roster.value!.sort, key) });   // from the effective order, not the address's (an unknown key shows the default)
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
      <AgentRoster v-else :roster="roster" @talk="panel.show" @sort="sortBy" />
    </template>

    <SessionTalk v-model:open="panel.open.value" :title="panel.title.value" :conversations="panel.conversations.value" :session="panel.session.value"
                 :persona="panelFace" :agent-to="panel.agent.value ? agentPath(panel.agent.value) : ''" :send="panel.send"
                 :selected="panel.selected.value" :fresh="panel.fresh.value"
                 @pick="panel.pick" @begin="panel.begin" @retitled="panel.reload" />
  </AppPage>
</template>
