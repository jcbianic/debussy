<script setup lang="ts">
definePageMeta({
  crumbs: [{ label: tk("plan.title") }],
  commands: PLAN_COMMANDS,
  reads: ({ query }) => { const cut = planCut(query), read = planReads(); return [read.at(planTriageCut(cut)), read.at(cut), read.team(), read.addressees()]; },
});
const { t } = useI18n();
const tongue = useTongue();
const route = useRoute();
useHead({ title: () => t("plan.title") });

const cut = computed(() => planCut(route.query));
const triage = usePlanTriage(cut);
await triage.ready;
const tab = computed(() => planTab(route.query));
const road = usePlanRoadmap(cut);
await road.ready;   // read on the server too: the road is drawn as the browser will
const team = usePlanTeam(), teamOpen = team.open;
await team.ready;   // the team is read on the server too: the rail is drawn as the browser will
const router = useRouter();
const recruit = computed({
  get: () => planRecruit(route.query),
  set: (id: string) => { const { recrue: _, ...rest } = route.query; void router.push({ query: { ...rest, ...planRecruitQuery(id) } }); },
});
// The scope: the boards the page is limited to, in the address (`?board=`). The selector (a presenter) takes it as a model; setting it writes the address and keeps everything else.
const scopes = triage.scopes;
const scope = computed({
  get: () => cut.value.boards,
  set: (boards: string[]) => { const { board: _, ...rest } = route.query; void router.push({ query: { ...rest, ...(boards.length ? { board: boards.join(",") } : {}) } }); },
});
const scopeName = computed(() => { const o = planScopeOf(cut.value, scopes.value); return !o ? t("plan.scope.some", { n: cut.value.boards.length }, cut.value.boards.length) : o.kind === "group" ? t("plan.scope.group", { name: o.name }) : o.name; });
const whole = computed(() => ({ query: Object.fromEntries(Object.entries(route.query).filter(([k]) => k !== "board")) }));
const talking = computed(() => !!recruit.value && team.recruits.value.some((r) => r.agent === recruit.value));
const tabs = computed(() => planTabs(tongue.value, cut.value, recruit.value));
const counts = computed(() => ({ [tabs.value[0]!.label]: triage.intakes.value.length }));
const capturing = ref(false);

/** A key acts on the triage only where it is shown, with an intake in front and no dialog open. */
const sorting = () => tab.value === "tri" && !capturing.value && triage.current.value !== null;
const when = (act: () => unknown) => () => { if (sorting()) void act(); };
useCommands(() => ({
  "plan.rank": when(triage.rank),
  "plan.clarify": when(triage.clarify),
  "plan.merge": when(() => { triage.merging.value = true; triage.dropping.value = false; }),
  "plan.drop": when(() => { triage.dropping.value = true; triage.merging.value = false; }),
  "plan.undo": () => void triage.undo(),
  "plan.next": when(() => triage.move(1)),
  "plan.previous": when(() => triage.move(-1)),
  "plan.capture": () => { capturing.value = true; },
}));
</script>

<template>
  <AppPage :needs="planNeeds(tab, road.columns.value.length)" :rail-wide="talking">
    <template #title>{{ t("plan.title") }}<PlanScope v-model="scope" :options="scopes" /></template>
    <template #meta>
      <BaseMeta class="meta--fixed"><span>{{ t("plan.meta") }}</span></BaseMeta>
      <BaseMeta v-if="cut.boards.length" class="meta--fixed" data-test="plan-limited"><span>{{ t("plan.scope.limited", { scope: scopeName }) }}</span> <NuxtLink :to="whole">{{ t("plan.scope.full") }}</NuxtLink></BaseMeta>
    </template>
    <template #actions><UButton size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('plan.capture.action')" data-test="plan-capture-open" @click="capturing = true" /></template>
    <BaseTabs :tabs="tabs" :label="t('plan.tabs.label')" :counts="counts" />
    <PlanTriageRegion v-if="tab === 'tri'" v-model:capturing="capturing" :cut="cut" />
    <template v-else>
      <PlanForYouRegion :cut="cut" />
      <PlanRoadmapRegion :cut="cut" />
    </template>
    <template #rail>
      <BaseFold v-model:open="teamOpen" name="plan-team" :title="t('plan.team.title')" icon="i-lucide-users" :count="team.recruits.value.length">
        <PlanTeamRegion v-model:recruit="recruit" />
      </BaseFold>
      <BaseFold v-if="recruit" name="plan-talk" :title="t('plan.talk.fold')" icon="i-lucide-message-square">
        <PlanTalkRegion v-model:recruit="recruit" />
      </BaseFold>
    </template>
  </AppPage>
</template>
