<script setup lang="ts">
// Orchestrator: the page Planification (ADR 0110). Its views are in the address (`?vue=tri|route`): the triage, where the Director sorts the
// intakes still raw (their ideas, noted here, and the issues of the boards' groups) and decides each from the keyboard without a card being
// born, and the road, the horizons in columns where an intake is placed (its cut in `?coupe=`). The page binds the keys of the sorting (planCommands: r p m x z j k n) on the state the triage
// region draws, reads the plan first (so the server draws what the browser will), and counts what waits on the tab and in the sidebar. Its rail holds the plan's team and the conversation with a
// recruit (`?recrue=<id>`, card 346): the page only translates the address into the regions' `v-model:recruit`.
definePageMeta({ crumbs: [{ label: tk("plan.title") }], commands: PLAN_COMMANDS });
const { t } = useI18n();
const tongue = useTongue();
const route = useRoute();
useHead({ title: () => t("plan.title") });

const triage = usePlanTriage();
await triage.ready;
const tab = computed(() => planTab(route.query));
const cut = computed(() => planCut(route.query));
await usePlanRoadmap(cut).ready;   // read on the server too: the road is drawn as the browser will
await usePlanTeam().ready;   // the team is read on the server too: the rail is drawn as the browser will
// The rail: the plan's team and, once a recruit is chosen, the conversation with it. The address says which (`?recrue=`); the regions take it as a model, for a region does not navigate.
const router = useRouter();
const recruit = computed({
  get: () => planRecruit(route.query),
  set: (id: string) => { const { recrue: _, ...rest } = route.query; void router.push({ query: { ...rest, ...planRecruitQuery(id) } }); },
});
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
  <AppPage>
    <template #title>{{ t("plan.title") }}</template>
    <template #meta><BaseMeta class="meta--fixed"><span>{{ t("plan.meta") }}</span></BaseMeta></template>
    <template #actions><UButton size="sm" color="neutral" variant="outline" icon="i-lucide-plus" :label="t('plan.capture.action')" data-test="plan-capture-open" @click="capturing = true" /></template>
    <BaseTabs :tabs="tabs" :label="t('plan.tabs.label')" :counts="counts" />
    <PlanTriageRegion v-if="tab === 'tri'" v-model:capturing="capturing" />
    <template v-else>
      <PlanForYouRegion />
      <PlanRoadmapRegion :cut="cut" />
    </template>
    <template #rail>
      <BaseFold name="plan-team" :title="t('plan.team.title')" icon="i-lucide-users">
        <PlanTeamRegion v-model:recruit="recruit" />
      </BaseFold>
      <BaseFold v-if="recruit" name="plan-talk" :title="t('plan.talk.fold')" icon="i-lucide-message-square">
        <PlanTalkRegion v-model:recruit="recruit" />
      </BaseFold>
    </template>
  </AppPage>
</template>
