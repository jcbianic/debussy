<script setup lang="ts">
import { agentRoster, nextRosterSort, rosterCounts, rosterQuery, rosterState, type RosterState } from "../../utils/roster";

definePageMeta({ crumbs: [{ label: tk("agent.agents") }], reads: () => [agentReads().list()] });
const { t } = useI18n();
const tongue = useTongue();
useHead({ title: () => t("agent.agents") });

const { ready, data, agents, error } = useAgentList();
await ready;
const route = useRoute();
const router = useRouter();
const roster = computed(() => (data.value ? agentRoster(data.value, rosterState(route.query), tongue.value) : null));
const places = computed(() => [{ id: "", label: t("agent.roster.all") }, ...(roster.value?.places ?? []).map((p) => ({ id: p.scope, label: p.name }))]);
const show = (state: RosterState) => router.replace({ query: rosterQuery(route.query, state) });
const choose = (place: string) => show({ place, sort: roster.value!.sort });
const sortBy = (key: string) => show({ place: roster.value!.place, sort: nextRosterSort(roster.value!.sort, key) });
const panel = useAgentTalkPanel();
const panelFace = computed(() => { const a = panel.detail.value?.agent; return a ? { id: a.id, name: a.shown, has_face: !!a.face } : null; });
</script>

<template>
  <AppPage>
    <template #title>{{ $t('agent.agents') }}</template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span v-if="roster && agents.length" data-test="agents-counts">{{ rosterCounts(roster.counts, tongue) }}</span><span v-else>{{ $t('agent.page.agentsMeta') }}</span></BaseMeta>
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
