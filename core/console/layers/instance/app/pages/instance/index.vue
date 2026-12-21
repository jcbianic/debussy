<script setup lang="ts">
// Orchestrator: the Instance page, a control room. At the top, the instance (its icon, name, version, Product, the Debussy that runs
// it); then what waits for the Director, each thing with its act (computed by the domain); then its panels: the definition (its icon,
// changed from here, and the restart), Debussy (its versions, its update), its boards (a page apart), its library (the page Library), its sessions, one per subject,
// each held on its own session page, and the journal of its cards (every card's lines); the rail keeps the repository, the engine and the state. A restart or an update is
// followed on the page.
import type { AttentionAct } from "../../utils/instance";
import type { JournalAttachment, JournalLine } from "~/utils/journal";

definePageMeta({ crumbs: [{ label: tk("shell.crumbs.instance") }] });
const { ready, about, error, update, check, checking, failure, apply, applying, applyFailure } = useInstance();
const upkept = useInstanceUpkeep();
const evolution = useEvolutionDialog(() => "instance");   // « Demander une évolution » (ADR 0101), asked from the instance
const { repository } = useInstanceRepository();   // the header's pill reads the same key: the rail says where the folder stands
const avatar = useInstanceAvatar();   // the Director's image
const keys = useInstanceShortcuts();   // the console's shortcuts the instance chooses: a line, and their page
const { upkeep, transition, draft, starting, startFailure, restarting, restartFailure, settingIcon, iconFailure } = upkept;
const kinds = ref<readonly string[]>([]);   // the kinds kept: all, or the incidents
const journal = useJournal(() => "*", { poll: true, kinds: () => kinds.value });
const { who, lines, more, older, digest, goTo, rhythmOpen } = journal;
/** Where the owner of a line leads: a card; a board. */
const journalLink = (l: JournalLine) => (journalOwner(l).kind === "card" ? cardPath({ id: Number(journalOwner(l).ref) }) : boardPath(journalOwner(l).ref));
/** Where a number of the glance leads: a card, or a board. */
const ownerTo = (owner: string) => (owner.startsWith("card:") ? cardPath({ id: Number(owner.slice(5)) }) : boardPath(owner.split(":").slice(1).join(":")));
await Promise.all([ready, upkept.ready, journal.ready, keys.ready, avatar.ready]);
const now = useNow();
const instanceDraft = useInstanceDraft(() => about.value?.instance?.id ?? "");   // the header's window: a conflict opens it, a failed publication asks again from here
const clock = () => now.value;   // the page's clock for what it draws, a getter that does not change: each presenter draws again only when a time it says does
const today = computed(() => journalUtcDay(now.value));   // the day the glance says, which moves once a day
const fileTo = (l: JournalLine) => cardArtifactUrl(Number(journalOwner(l).ref), l.id);   // functions of the page: an arrow of its template is a new prop at each render, and every line of the journal is drawn again
const attachmentTo = (l: JournalLine, f: JournalAttachment) => cardFileUrl(Number(journalOwner(l).ref), f.name);
const stamp = useInstanceIconStamp();
const { t } = useI18n();
const tongue = useTongue();
useHead({ title: () => t("shell.crumbs.instance") });

const busyAct = computed<AttentionAct | "">(() =>
  restarting.value ? "restart" : applying.value ? "update" : starting.value ? "start" : "");

async function act(a: AttentionAct) {
  const opened = upkeep.value?.attention?.find((x) => x.act === "open")?.session;
  if (a === "restart") await upkept.restart();
  else if (a === "update") await apply();
  else if (a === "start") await upkept.start();
  else if (a === "open" && opened) await navigateTo(sessionPath({ id: opened }));
  else if (a === "library") await navigateTo("/library/updates");
  else if (a === "connectors") await navigateTo(connectorsPath(upkeep.value?.attention?.find((x) => x.act === "connectors")));
  else if (a === "agents") await navigateTo("/agents");
}
const toast = useToast();
async function copy(text: string) {
  const done = await copyText(text);
  toast.add(done ? { title: t("instance.attention.copied"), description: text } : { title: t("instance.attention.copyFailed"), description: text, color: "error" });
}
</script>

<template>
  <AppPage :rail-label="t('shell.crumbs.instance')">
    <template #title>
      <span class="instance-title"><InstanceLogo :src="instanceIconUrl(about?.instance, stamp)" :initial="instanceInitial(about)" />{{ displayName(about) }}</span>
    </template>
    <template v-if="about" #meta>
      <BaseMeta data-test="identity">
        <i18n-t v-if="about.instance" keypath="instance.identity" tag="span"><template #version><span class="mono">{{ about.instance.version }}</span></template></i18n-t>
        <a v-if="about.instance?.product" :href="instanceProductUrl(about.instance.product)" target="_blank" rel="noopener" class="instance-link mono" data-test="product">
          {{ about.instance.product }} <UIcon name="i-lucide-external-link" class="icon-s" />
        </a>
        <i18n-t keypath="instance.runs" tag="span"><template #version><span class="mono">{{ debussyVersion(about, update) }}</span></template><template #engine>{{ instanceEngine(about, tongue) }}</template></i18n-t>
      </BaseMeta>
    </template>

    <BaseNotice v-if="error" tone="bad" icon="i-lucide-unplug">{{ t("instance.gateway") }}</BaseNotice>
    <template v-else-if="about">
      <div class="instance-page">
        <InstanceSetupRegion mode="instance" />
        <InstanceTransition v-if="transition" :transition="transition" :phase="upkeep?.phase ?? null" :update="upkeep?.update ?? null" :clock="clock"
                            @dismiss="upkept.dismiss" @draft="instanceDraft.open.value = true" @publish="instanceDraft.publish" />
        <BaseNotice v-if="!about.instance" icon="i-lucide-info"><i18n-t keypath="instance.bare" tag="span"><template #file><code>{{ INSTANCE_FILE }}</code></template></i18n-t></BaseNotice>
        <template v-else>
          <BaseNotice v-for="f in [restartFailure, applyFailure, iconFailure, instanceDraft.failure.value].filter(Boolean)" :key="f" tone="bad" icon="i-lucide-circle-alert">{{ f }}</BaseNotice>
          <InstanceAttention :clock="clock" :items="upkeep?.attention ?? []" :busy="busyAct" @act="act" @copy="copy" />
        </template>
        <div class="instance-panels">
          <InstanceDefinitionPanel v-if="about.instance" :running="about.instance" :defined="upkeep?.defined ?? null" :changes="upkeep?.changes ?? []"
                                   :problem="upkeep?.problem ?? ''" :busy="restarting" :restarting="instanceBusy(upkeep, 'restart')" :sending="settingIcon"
                                   @restart="upkept.restart" @icon="upkept.setIcon" />
          <InstanceDirectorAvatar v-if="avatar.persona.value" :persona="avatar.persona.value" :stamp="avatar.stamp.value" :sending="avatar.sending.value"
                                  :removing="avatar.removing.value" :failure="avatar.sendFailure.value || avatar.removeFailure.value"
                                  @send="avatar.send" @remove="avatar.remove" />
          <InstanceDebussyPanel :update="update" :checking="checking" :check-error="failure" :phase="upkeep?.phase ?? null" :clock="clock"
                                :updatable="about.updatable" :applying="applying" :updating="instanceBusy(upkeep, 'update')" apply-error=""
                                :versions="instanceVersions(about, update)" @check="check" @apply="apply" />
          <InstanceSessions v-if="about.instance" v-model="draft" v-model:files="upkept.files.value" :sessions="upkeep?.sessions ?? []" :busy="starting" :failure="startFailure" :clock="clock"
                            :evolve="evolution.available.value" @start="upkept.start" @evolve="evolution.open.value = true" />
          <BaseAskEvolutionDialog v-if="about.instance" v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" from="instance" :from-name="displayName(about)" :target="evolution.target.value"
                                  :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
          <InstanceLoginsRegion v-if="about.instance" />
          <InstanceBoards v-if="about.instance" />
          <InstanceLibrary v-if="about.instance" />
          <InstanceArtifactsRegion v-if="about.instance" />
          <InstanceShortcutsPanel v-if="about.instance" :shortcuts="keys.shortcuts.value ?? null" />
          <section class="instance-panel instance-panel--wide" data-test="instance-journal">
            <header class="instance-panel__head"><h2>{{ t("instance.journal") }}</h2></header>
            <BaseJournalToday v-if="digest" :digest="digest" :day="today" :clock="clock" :owner-to="ownerTo" />
            <BaseJournalRhythm v-if="digest" v-model:open="rhythmOpen" :digest="digest" :clock="clock" @day="goTo" />
            <BaseJournal v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :clock="clock" :scope="'*'" :digest="digest" :line-to="journalLink" :file-to="fileTo" :attachment-to="attachmentTo"
                         :empty="kinds.length ? t('instance.incidentsEmpty') : t('instance.empty')" @older="older">
              <template #filters><BaseJournalKinds v-model="kinds" /></template>
            </BaseJournal>
          </section>
        </div>
      </div>
    </template>

    <template v-if="about" #rail>
      <InstanceRail :about="about" :upkeep="upkeep ?? null" :update="update" :repository="repository" :clock="clock" />
    </template>
  </AppPage>
</template>
