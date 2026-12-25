<script setup lang="ts">
import { BOARD_COMMANDS } from "../../../utils/boards";

definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance"), to: "/instance" }, { label: tk("shell.sidebar.boards"), to: "/instance/boards" }, { param: "id" }], commands: BOARD_COMMANDS });
const route = useRoute();
const id = computed(() => String(route.params.id));
const c = useBoardConfig(id);
const { copy } = useNotify();
const now = useNow();
const { mode, data, error, file, flow, flowProblem, selected, lit, flowType, zonesFolded, cursor, draft, dirty, editing, paths, cloning, grouping, groupForm } = c;
const talk = useBoardSteward(data, c.refresh, true, c.ready);
const narrow = useAside().narrow;
const speaker = useDirectorSpeaker();
const director = computed(() => directorVoice(speaker.director.value, tongue.value));
const { docked } = useBoardDockedTalk(talk.open);
const dropped = ref(false);
const about = computed(() => { const s = dropped.value ? undefined : flow.value?.states.find((x) => x.id === selected.value); return s ? { id: s.id, label: s.label } : null; });
watch(selected, () => { dropped.value = false; });
const tongue = useTongue();
const stewardFace = computed(() => boardFaceOf(team.recruits.value, data.value?.board.steward?.agent ?? "") ?? talk.stewardPersona.value);
const send = async (text: string, attached: File[]) => { await c.tell(aboutMessage(text, about.value, tongue.value), attached, talk.target.value); await talk.told(); };
const message = ref("");
const files = ref<File[]>([]);
const pickState = (id: string) => { selected.value = id; if (narrow.value) talk.open.value = false; };
const showTalk = (key: string) => { talk.pick(key); talk.open.value = true; };
const beginTalk = () => { talk.begin(); talk.open.value = true; };
const team = useBoardRecruits(id, () => data.value?.board.updated_at ?? "");
const routined = useBoardRoutines(id, c.data, c.ready);
await Promise.all([c.ready, team.ready, routined.ready]);
useCommands(() => boardActs({ step: talk.open.value && talk.walkable.value.length > 1 ? talk.step : undefined, steward: data.value?.board.steward ? () => { talk.open.value = !talk.open.value; } : undefined }));
const { t } = useI18n();
const health = computed(() => (data.value ? boardHealth({ file: file.value, board: data.value.board, dirty: dirty.value, refused: c.placesProblem.value, stale: c.stale.value }) : null));
const modes = computed(() => [{ id: "view" as const, label: t("board.settings.mode.view") }, { id: "file" as const, label: t("board.settings.mode.file") }, { id: "versions" as const, label: t("board.settings.mode.versions") }]);
const families = computed(() => (data.value ? boardSettings(data.value, c.places.value, team.recruits.value, routined.routines.value) : []));
const tally = computed(() => boardTally(families.value));
const alerts = computed(() => boardAlerts(families.value));
const settings = useTemplateRef("settings");
const gotoFamily = async (id: string) => { if (mode.value !== "view") await c.setMode("view"); await nextTick(); settings.value?.goto(id); };
const label = useLabel();
useHead({ title: () => t("board.configTitle", { name: data.value?.board.name ?? id.value }) });
</script>

<template>
  <AppPage v-if="data" :rail-label="t('board.one')" head="card">
    <template #title><BaseMark :icon="boardIcon(data.board)" :tint="data.board.color" size="l" data-test="board-mark" />{{ data.board.name }}</template>
    <template #meta>
      <BaseMeta class="num" data-test="board-meta">
        <span>{{ data.board.problem ? t('board.unreadableShort') : t('board.config.states', { n: data.board.states.length }, data.board.states.length) }}</span>
        <span v-if="file && file.status !== 'same'" data-test="board-file-status">{{ t('board.config.file', { status: file.status === 'invalid' ? t('board.config.fileInvalid') : file.status === 'changed' ? t('board.config.fileChanged') : t('board.config.fileMissing') }) }}</span>
      </BaseMeta>
    </template>
    <template #description><BoardDescription :text="data.board.description" /></template>
    <template #actions>
      <BoardStewardPill v-if="data.board.steward" :board="data.board" :steward="data.steward ?? null" :persona="stewardFace" :presence="boardAgentPresence(team.recruits.value, data.board.steward.agent)" :tally="talk.tally.value" @open="talk.open.value = true" />
      <UButton icon="i-lucide-refresh-cw" color="neutral" variant="ghost" :label="t('board.config.reread')" data-test="board-file-reread" @click="c.reread" />
      <BoardEvolveRegion :id="data.board.id" v-slot="{ evolution, opened, begin }" :name="data.board.name" :post="boardIsPost(data.board)">
        <BoardMore :editable="false" :configurable="false" :to="boardConfigPath(data.board.id)" :evolution="evolution" @copy="copy(data.board.id)" @opened="opened" @evolve="begin" />
      </BoardEvolveRegion>
      <UButton :to="boardPath(data.board.id)" icon="i-lucide-kanban" color="neutral" variant="outline" :label="t('board.config.cards')" data-test="board-open" />
    </template>
    <template #rail>
      <BaseFold name="board-rail-workflow" :title="t('board.flowFacts.fold')" icon="i-lucide-workflow">
        <BoardWorkflowFacts :flow="flow" :selected="selected" :type="flowType" :director="director" @reveal="c.reveal" />
      </BaseFold>
      <BoardStewardRail :detail="data" :conversations="talk.conversations.value" :now="now" :persona="stewardFace" folded @pick="showTalk" @begin="beginTalk" />
      <BoardRail :detail="data" :recruits="team.recruits.value" :file="file" here />
    </template>
    <div class="board-dock" :data-docked="docked || undefined">
    <div class="board-dock__main">
    <BoardSettingsHealth v-if="health" :health="health" :updated="data.board.updated_at" :busy="editing.busy.value" :tally="boardIsPost(data.board) ? undefined : tally" :alerts="alerts" @save="c.save" @reset="c.reset" @resume="c.resume" @goto="gotoFamily" />
    <div v-if="!boardIsPost(data.board) && file" class="board-settings__tools" data-test="board-tools">
      <BaseSegmented :model-value="mode" :options="modes" :label="t('board.settings.mode.label')" data-test="board-mode" @update:model-value="c.setMode" />
      <BoardSettingsLegend v-if="mode === 'view'" :statuses="families.map((f) => f.status)" />
    </div>
    <BaseNotice v-if="boardIsPost(data.board)" tone="info" icon="i-lucide-lock" data-test="board-post-model">{{ label(BOARD_POST_MODEL_TEXT) }}</BaseNotice>
    <BoardSettings v-if="boardIsPost(data.board) || mode === 'view'" ref="settings" :detail="data" :families="families" :places="c.places.value" :recruits="team.recruits.value" :routines="routined.routines.value" :linked="c.linked.value" @reveal="c.reveal">
      <template #workflow>
        <BoardWorkflow v-model:type="flowType" :flow="flow" :problem="flowProblem" :selected="selected" :folded="zonesFolded" :lit="lit" :director="director" :compact="narrow" @select="(key) => (selected = key)" @fold="c.foldZone" @light="(agent) => (lit = agent)" />
      </template>
      <template #clones>
        <BoardRepository v-model:paths="paths" :clones="data.clones" :busy="cloning.busy.value" :failure="cloning.failure.value" @designate="c.designate" />
      </template>
      <template #groups>
        <BoardIssueGroups
          v-model:form="groupForm" :groups="[...data.board.issues, ...data.board.pulls]" :repositories="data.board.repositories" :busy="grouping.busy.value" :failure="grouping.failure.value"
          @set="c.setGroup" @remove="c.removeGroup"
        />
      </template>
      <template #lots><BoardLotsRegion :id="id" /></template>
    </BoardSettings>
    <BaseNotice v-if="!boardIsPost(data.board) && mode === 'file' && flowProblem" tone="bad" icon="i-lucide-circle-alert" data-test="board-flow-problem">{{ flowProblem }}</BaseNotice>
    <BoardVersionsRegion v-if="!boardIsPost(data.board) && mode === 'versions'" :board="id" :updated="data.board.updated_at" />
    <BoardDefinition v-if="!boardIsPost(data.board) && file && mode === 'file'" v-model="draft" :file="file" :busy="editing.busy.value" :failure="editing.failure.value" :dirty="dirty" :cursor="cursor" @save="c.save" @reset="c.reset" />
    </div>
    <BoardSteward v-if="data.board.steward" v-model:open="talk.open.value" v-model:message="message" v-model:files="files" v-model:archived="talk.archived.value" :board="data.board" :steward="talk.session.value" :conversations="talk.conversations.value" :selected="talk.selected.value"
                 :fresh="talk.fresh.value" :tally="talk.tally.value" :shown="talk.shown.value" :send="send" :busy="talk.closing.busy.value" :failure="talk.closing.failure.value" :persona="talk.stewardPersona.value" :narrow="narrow" :docked="docked" :about="about" :states="flow?.states.map((x) => x.id) ?? []"
                 @pick="talk.pick" @begin="talk.begin" @close="talk.close" @retitled="c.refresh" @unabout="dropped = true" @pick-state="pickState" />
    </div>
  </AppPage>
  <AppPage v-else>
    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t('board.page.notFound', { id }) }}</BaseNotice>
  </AppPage>
</template>
