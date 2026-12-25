<script setup lang="ts">
import type { AttentionAct } from "../../utils/instance";
import type { JournalAttachment, JournalFilter, JournalLine } from "~/utils/journal";

definePageMeta({
  crumbs: [{ label: tk("shell.crumbs.instance") }],
  reads: () => { const read = instanceReads(); return [read.upkeep(), read.setup(), read.shortcuts(), read.persona(), read.draft(), read.logins(), read.artifacts(), read.update(), read.repository()]; },
});
const { ready, about, error, update, check, checking, failure, apply, applying, applyFailure } = useInstance();
const upkept = useInstanceUpkeep();
const evolution = useEvolutionDialog(() => "instance");
const { repository } = useInstanceRepository();
const avatar = useInstanceAvatar();
const keys = useInstanceShortcuts();
const { upkeep, transition, draft, starting, startFailure, restarting, restartFailure, settingIcon, iconFailure } = upkept;
const route = useRoute();
const kinds = computed<readonly string[]>({   // in the address, so that the day's glance can lead to the journal narrowed
  get: () => { const f = journalFilter(route.query.journal); return f ? JOURNAL_FILTERS[f] : []; },
  set: (kept) => { void navigateTo({ query: { ...route.query, journal: journalFilterOf(kept) || undefined }, hash: route.hash }, { replace: true }); },
});
const moreTo = (what: JournalFilter | "waiting") => (what === "waiting" ? "/" : `/instance?journal=${what}#instance-journal`);   // what waits for the Director is Home's whole list
const journal = browserReads(() => useJournal(() => "*", { poll: true, kinds: () => kinds.value }));   // up to 500 lines, the last of the page: read once the rest is there
const { who, lines, more, older, digest, goTo, rhythmOpen } = journal;
const journalLink = (l: JournalLine) => (journalOwner(l).kind === "card" ? cardPath({ id: Number(journalOwner(l).ref) }) : boardPath(journalOwner(l).ref));
const ownerTo = (owner: string) => (owner.startsWith("card:") ? cardPath({ id: Number(owner.slice(5)) }) : boardPath(owner.split(":").slice(1).join(":")));
// Back to a place of the page: its lines are awaited, or the page is too short to hold it.
const back = import.meta.client && !useNuxtApp().isHydrating && (history.state as { scroll?: { top?: number } } | null)?.scroll?.top;
await Promise.all([ready, upkept.ready, keys.ready, avatar.ready, useInstanceSetup().ready, back ? journal.ready : undefined]);   // the setup too, which its region reads: drawn after the page, it would push away the section an anchor has just reached
const now = useNow();
const instanceDraft = useInstanceDraft(() => about.value?.instance?.id ?? "");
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
const { copy } = useNotify();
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
          <BaseNotice v-for="f in [upkept.unreadable.value, restartFailure, applyFailure, iconFailure, instanceDraft.failure.value].filter(Boolean)" :key="f" tone="bad" icon="i-lucide-circle-alert">{{ f }}</BaseNotice>
          <InstanceAttention :clock="clock" :items="upkeep?.attention" :busy="busyAct" @act="act" @copy="copy" />
        </template>
        <div class="instance-panels">
          <InstanceDefinitionPanel v-if="about.instance" :running="about.instance" :defined="upkeep?.defined ?? null" :changes="upkeep?.changes"
                                   :problem="upkeep?.problem ?? ''" :busy="restarting" :restarting="instanceBusy(upkeep, 'restart')" :sending="settingIcon"
                                   @restart="upkept.restart" @icon="upkept.setIcon" />
          <InstanceDirectorAvatar v-if="avatar.persona.value" :persona="avatar.persona.value" :stamp="avatar.stamp.value" :sending="avatar.sending.value"
                                  :removing="avatar.removing.value" :failure="avatar.sendFailure.value || avatar.removeFailure.value"
                                  @send="avatar.send" @remove="avatar.remove" />
          <InstanceDebussyPanel :update="update" :checking="checking" :check-error="failure" :phase="upkeep?.phase ?? null" :clock="clock"
                                :updatable="about.updatable" :applying="applying" :updating="instanceBusy(upkeep, 'update')" apply-error=""
                                :versions="instanceVersions(about, update)" @check="check" @apply="apply" />
          <InstanceSessions v-if="about.instance" v-model="draft" v-model:files="upkept.files.value" :sessions="upkeep?.sessions" :busy="starting" :failure="startFailure" :clock="clock"
                            :steward="upkeep?.steward ?? null" :evolve="evolution.available.value" @start="upkept.start" @evolve="evolution.open.value = true" />
          <BaseAskEvolutionDialog v-if="about.instance" v-model:open="evolution.open.value" v-model:message="evolution.message.value" v-model:files="evolution.files.value" from="instance" :from-name="displayName(about)" :target="evolution.target.value"
                                  :busy="evolution.busy.value" :failure="evolution.failure.value" @asked="evolution.submit" />
          <InstanceLoginsRegion v-if="about.instance" />
          <InstanceBoards v-if="about.instance" />
          <InstanceLibrary v-if="about.instance" />
          <InstanceArtifactsRegion v-if="about.instance" />
          <InstanceShortcutsPanel v-if="about.instance" :shortcuts="keys.shortcuts.value ?? null" />
          <section class="instance-panel instance-panel--wide" data-test="instance-journal">
            <header class="instance-panel__head"><h2>{{ t("instance.journal") }}</h2></header>
            <BaseJournalToday v-if="digest" :digest="digest" :day="today" :clock="clock" :owner-to="ownerTo" titled :more-to="moreTo" />
            <BaseJournalRhythm v-if="digest" v-model:open="rhythmOpen" :digest="digest" :clock="clock" @day="goTo" />
            <BaseJournal id="instance-journal" v-model:who="who" :lines="lines" :more="more" :busy="journal.busy.value" :failure="journal.failure.value" :clock="clock" :scope="'*'" :digest="digest" :line-to="journalLink" :file-to="fileTo" :attachment-to="attachmentTo"
                         :empty="kinds.length ? t('shell.journal.kinds.none') : t('instance.empty')" @older="older">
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
