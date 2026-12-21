<script setup lang="ts">
// A board's configuration, a page of the instance (reached from the list of its boards), in two modes (`?vue=`): the view, what the board is set to do,
// and the file, its definition to edit (and, when it no longer reads, why, to repair it); the workflow it draws is a section of the view, which follows the draft; a banner above both says how the
// file stands and, while a draft waits, that the view shows the active definition. Its issue groups (this machine's, kept by the ledger: what its cards are armed from) and its lots (the same);
// in the rail, its steward's conversations (which open its panel), its definition (the date of the active one, how its file stands, the cards late) and its posts held (folded): its repositories, their clones and its recipes are sections of the view. In the file's mode, the file alone: its path, its state and its text; the drawing, the groups and the clones are sections of the view. Its steward has its pill in the header, as on the board's own page, and its panel with the conversation. Its file is read when shown, not on every tick: « Relire le fichier » reads it again. It alone reads and
// acts; the components present.
import { BOARD_COMMANDS } from "../../../utils/boards";

definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance"), to: "/instance" }, { label: tk("shell.sidebar.boards"), to: "/instance/boards" }, { param: "id" }], commands: BOARD_COMMANDS });
const route = useRoute();
const id = computed(() => String(route.params.id));
const c = useBoardConfig(id);
const copy = useCopyId();
const now = useNow();
useCrumbName(id, () => c.data.value?.board.name);   // the crumb says the board's name, never its id
const { mode, data, error, file, flow, flowProblem, selected, lit, flowType, zonesFolded, cursor, draft, dirty, editing, paths, cloning, grouping, groupForm } = c;
// Its steward's conversation, read while the panel is open; what is told is read again once told.
const talk = useBoardSteward(data, c.refresh, true);   // `always`: the rail lists its conversations
const narrow = useAside().narrow;
const speaker = useDirectorSpeaker();
const director = computed(() => directorVoice(speaker.director.value));   // the Director's face on the workflow: the shell's, as the header draws it
const { docked } = useBoardDockedTalk(talk.open);   // above 1100 px the conversation is a column beside the drawing, which stays within reach
// The state chosen in the drawing goes with the message (a cross lets it go); a state the steward names, pressed, is chosen, and under 1100 px the panel steps aside to show it.
const dropped = ref(false);
const about = computed(() => { const s = dropped.value ? undefined : flow.value?.states.find((x) => x.id === selected.value); return s ? { id: s.id, label: s.label } : null; });
watch(selected, () => { dropped.value = false; });
const tongue = useTongue();
const stewardFace = computed(() => talk.stewardPersona.value ?? flowPersona(flow.value, flow.value?.steward ?? ""));   // its face and its name even before it has a conversation
const send = async (text: string, attached: File[]) => { await c.tell(aboutMessage(text, about.value, tongue.value), attached, talk.target.value); await talk.told(); };
const message = ref("");   // the panel's request field, which this page does not use
const files = ref<File[]>([]);
const pickState = (id: string) => { selected.value = id; if (narrow.value) talk.open.value = false; };
// From the rail: a conversation shown, or begun, in the panel.
const showTalk = (name: string) => { talk.pick(name); talk.open.value = true; };
const beginTalk = () => { talk.begin(); talk.open.value = true; };
// Its team, for the posts held (the Postes fold of the rail): the same read as the board's page, from the board's own route.
const team = useBoardRecruits(id, () => data.value?.board.updated_at ?? "");
const routined = useBoardRoutines(id, c.data, c.ready);   // the same read as the board's page: one key
await Promise.all([c.ready, team.ready, routined.ready]);
// Its commands' acts (ADR 0031): the previous and the next conversation with its steward, while the panel is open with two or more.
useCommands(() => boardActs({ step: talk.open.value && talk.walkable.value.length > 1 ? talk.step : undefined, steward: data.value?.board.steward ? () => { talk.open.value = !talk.open.value; } : undefined }));
const { t } = useI18n();
const health = computed(() => (data.value ? boardHealth({ file: file.value, board: data.value.board, dirty: dirty.value, refused: c.placesProblem.value, stale: c.stale.value }) : null));
const modes = computed(() => [{ id: "view" as const, label: t("board.settings.mode.view") }, { id: "file" as const, label: t("board.settings.mode.file") }]);
// What the view says: a family per table of the file (its status, its count, its lines), over the active definition's places; a routine held makes its family warn.
const families = computed(() => (data.value ? boardSettings(data.value, c.places.value, team.recruits.value, routined.routines.value) : []));
const tally = computed(() => boardTally(families.value));
const alerts = computed(() => boardAlerts(families.value));
const settings = useTemplateRef("settings");
// From the banner: to a family's section, from the file's mode too.
const gotoFamily = async (id: string) => { if (mode.value !== "view") await c.setMode("view"); await nextTick(); settings.value?.goto(id); };
const label = useLabel();
useHead({ title: () => t("board.configTitle", { name: data.value?.board.name ?? id.value }) });
useCrumbName(id, () => data.value?.board.name);   // reached by its emitted id, its crumb says its name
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
      <BoardStewardPill v-if="data.board.steward" :board="data.board" :steward="data.steward ?? null" :persona="stewardFace" :presence="boardAgentPresence(team.recruits.value, flow?.steward ?? '')" :tally="talk.tally.value" @open="talk.open.value = true" />
      <UButton icon="i-lucide-refresh-cw" color="neutral" variant="ghost" :label="t('board.config.reread')" data-test="board-file-reread" @click="c.reread" />
      <BoardMore :editable="false" :configurable="false" :to="boardConfigPath(data.board.id)" @copy="copy(data.board.id)" />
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
