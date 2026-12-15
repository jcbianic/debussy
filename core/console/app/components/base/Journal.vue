<script setup lang="ts">
// A journal as a frieze (the V4 drew a card's): by day, the newest first, a sticky header each; a day is made of episodes (the lines of one
// owner and one side written close together), each with a pastille for its kind (a verdict, a return, an end, the Director's act, a board's
// line). An episode's facts are read as lines; its traces (deposits, « où en est la carte ») are folded in one summary, and open on a click:
// the files with their versions, a thumbnail of each image loaded only then. It names an episode's owner once (a card's number and title, a
// board's name) when that is not the scope the page reads (`scope`), unless the page hides it (`owner`, a card's page). The links are the
// page's (props in, nothing read, nothing navigated here): `lineTo`, where an owner leads (empty: nowhere, the name alone); `fileTo`, the
// file a deposit holds; `attachmentTo`, the file a line was written with. Whose lines it shows (`who`) is the caller's, read by the gateway; the page puts its own filters in the slot
// `filters`; older lines are asked for (`older`) while `more`. Nothing here writes.
import type { JournalDigest, JournalEpisode, JournalAttachment, JournalLine, JournalWho } from "~/utils/journal";

const props = withDefaults(defineProps<{ lines: readonly JournalLine[]; clock: () => number; scope: string; owner?: boolean; digest?: JournalDigest; lineTo?: (line: JournalLine) => string; fileTo?: (line: JournalLine) => string; attachmentTo?: (line: JournalLine, file: JournalAttachment) => string; more?: boolean; busy?: boolean; failure?: string; empty?: string }>(), {
  owner: true, digest: undefined, lineTo: undefined, fileTo: undefined, attachmentTo: undefined, more: false, busy: false, failure: "", empty: undefined,
});
const { t } = useI18n();
const tongue = useTongue();
const { zone, hour } = useFormat();
const who = defineModel<JournalWho>("who", { default: "all" });
defineEmits<{ older: [] }>();
const WHO = computed<{ id: JournalWho; label: string }[]>(() => [{ id: "all", label: t("shell.journal.who.all") }, { id: "director", label: t("shell.journal.who.director") }]);
const waitsOf = computed(() => (props.digest ? journalWaits(props.digest) : new Map()));
const maxHour = computed(() => Math.max(0, ...(props.digest?.days.flatMap((x) => x.hours) ?? [])));
/** The page's clock held still within the reader's day: the days' names (« Aujourd'hui », « Hier ») move with the day alone, so a tick draws no day again. */
const dayNow = computed((before?: number) => { const n = props.clock(); return before !== undefined && dayOf(before, zone.value) === dayOf(n, zone.value) ? before : n; });
const days = computed(() => journalDays(props.lines, dayNow.value, zone.value, tongue.value).map((d) => ({ ...d, episodes: d.episodes.map((e) => ({ e, fold: journalFold(e, tongue.value), tone: journalEpisodeTone(e), icon: journalEpisodeIcon(e), step: journalEpisodeStep(e), span: Date.parse(e.lines[e.lines.length - 1]!.at) - Date.parse(e.lines[0]!.at), waits: journalEpisodeWaits(e, waitsOf.value.get(e.owner)) })), stats: props.digest?.days.find((x) => x.day === d.day) })));
const folded = computed(() => days.value.flatMap((d) => d.episodes).filter((x) => x.fold.summary));
const opened = reactive(new Set<number>());   // the folds open, by their episode
const repliesOpen = reactive(new Set<number>());   // the episodes whose replies are all shown
const allOpen = computed(() => folded.value.length > 0 && folded.value.every((x) => opened.has(x.e.id)));
const toggle = (e: JournalEpisode) => { if (!opened.delete(e.id)) opened.add(e.id); };
const toggleAll = () => { const close = allOpen.value; for (const x of folded.value) { if (close) opened.delete(x.e.id); else opened.add(x.e.id); } };
/** What an owner is called, in words: a card by its number and title, anything else by its name. */
const ownerText = (l: JournalLine) => (journalOwner(l).kind === "card" ? t("shell.journal.cardOwner", { ref: journalOwner(l).ref, name: l.owner_name }) : l.owner_name || journalOwner(l).ref);
/** How long a wait lasted or has lasted: to now while it is open. */
const waited = (w: { start: string; end: string; open: boolean }) => journalDuration(((w.open ? props.clock() : Date.parse(w.end)) - Date.parse(w.start)) / 1000, tongue.value);
/** A wait's key among the journal's: what its duration is worked out from. */
const waitKey = (w: { start: string; end: string; open: boolean }) => `${w.start}/${w.open ? "" : w.end}`;
/** The waits' durations from the clock, by their key: a tick draws again only the episode whose words it changed. */
const waitTexts = computed<Record<string, string>>((before) => keepSame(before, Object.fromEntries(days.value.flatMap((d) => d.episodes.flatMap((x) => x.waits)).map((w) => [waitKey(w), waited(w)]))));
const named = (e: JournalEpisode) => props.owner && e.owner !== props.scope;
</script>

<template>
  <div class="journal" data-test="journal">
    <div class="journal__bar">
      <BaseSegmented v-model="who" :options="WHO" :label="t('shell.journal.who.label')" />
      <slot name="filters" />
      <UButton v-if="folded.length" size="sm" color="neutral" variant="ghost" :icon="allOpen ? 'i-lucide-chevrons-down-up' : 'i-lucide-chevrons-up-down'" :label="allOpen ? t('shell.journal.foldAll') : t('shell.journal.unfoldAll')" @click="toggleAll" />
    </div>
    <BaseEmpty v-if="!lines.length">{{ who === "director" ? t('shell.journal.emptyDirector') : (empty ?? t('shell.journal.empty')) }}</BaseEmpty>
    <section v-for="d in days" :key="d.day" class="journal__day" data-test="journal-day" :data-day="d.day">
      <header class="journal__dayhead">
        <h3>{{ d.label }}</h3>
        <template v-if="d.stats"><BaseJournalHeat :hours="d.stats.hours" :max="maxHour" /><BaseJournalFacts :day="d.stats" /></template>
      </header>
      <article v-for="{ e, fold, tone, icon, step, span, waits } in d.episodes" :key="e.id" class="journal-episode" data-test="journal-episode" :data-tone="tone || undefined" :data-thin="fold.thin || undefined" :data-wait="waits.length ? (waits.some((w) => w.open) ? 'open' : 'past') : undefined">
        <time class="journal-episode__time num" :datetime="e.lines[e.lines.length - 1]!.at">{{ hour(e.lines[e.lines.length - 1]!.at) }}<small v-if="span >= 120_000">{{ t('shell.journal.since', { hour: hour(e.lines[0]!.at) }) }}</small></time>
        <span class="journal-episode__pastille" :data-tone="tone || undefined" :data-step="step ?? undefined" aria-hidden="true"><UIcon :name="icon" /></span>
        <div class="journal-episode__body">
          <template v-if="named(e)">
            <NuxtLink v-if="lineTo?.(e.lines[0]!)" :to="lineTo(e.lines[0]!)" class="journal-episode__owner" data-test="journal-owner">{{ ownerText(e.lines[0]!) }}</NuxtLink>
            <span v-else class="journal-episode__owner" data-test="journal-owner">{{ ownerText(e.lines[0]!) }}</span>
          </template>
          <ol v-if="fold.items.length">
            <template v-for="(item, i) in fold.items" :key="i">
              <BaseJournalLine v-if="item.type === 'line'" :line="item.line" :file-to="fileTo" :attachment-to="attachmentTo" />
              <template v-else>
                <BaseJournalLine v-for="r in repliesOpen.has(e.id) ? [...item.shown, ...item.more] : item.shown" :key="r.id" :line="r" :file-to="fileTo" :attachment-to="attachmentTo" />
                <li v-if="item.rest && !repliesOpen.has(e.id)" class="journal-line__rest"><button type="button" @click="repliesOpen.add(e.id)">{{ t('shell.journal.rest', { n: item.rest }) }}</button></li>
              </template>
            </template>
          </ol>
          <p v-for="w in waits" :key="w.start" class="journal-wait" :data-open="w.open || undefined" data-test="journal-wait"><UIcon name="i-lucide-clock" />{{ w.open ? t('shell.journal.waitOpen') : t('shell.journal.waitPast') }} {{ waitTexts[waitKey(w)] }}<template v-if="w.what.length"> · {{ w.what.join(", ") }}</template></p>
          <div v-if="fold.summary" class="journal-fold" data-test="journal-fold">
            <button type="button" class="journal-fold__toggle" :aria-expanded="opened.has(e.id)" @click="toggle(e)">
              <UIcon :name="opened.has(e.id) ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" /><span class="journal-fold__summary"><template v-for="(part, i) in fold.parts" :key="part"><template v-if="i"> · </template><span class="journal-fold__part">{{ part }}</span></template></span>
            </button>
            <div v-if="opened.has(e.id)" class="journal-fold__open">
              <ul v-if="fold.files.length" class="journal-fold__files">
                <li v-for="f in fold.files" :key="f.name">
                  <!-- a thumbnail exists only while the fold is open: nothing is asked of the gateway before -->
                  <img v-if="f.image && fileTo" :src="fileTo(f.latest)" :alt="f.name" loading="lazy">
                  <a v-if="fileTo" :href="fileTo(f.latest)" target="_blank" rel="noopener" class="card-link">{{ f.name }}</a><b v-else>{{ f.name }}</b>
                  <small>{{ f.label }}<template v-if="f.versions.length > 1"> · {{ t('shell.journal.versions', { n: f.versions.length }) }}</template></small>
                </li>
              </ul>
              <ol v-if="fold.progress.length || fold.others.length">
                <BaseJournalLine v-for="l in [...fold.progress, ...fold.others]" :key="l.id" :line="l" :file-to="fileTo" :attachment-to="attachmentTo" />
              </ol>
            </div>
          </div>
        </div>
      </article>
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div v-if="more" class="journal__more">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-history" :label="t('shell.journal.older')" :loading="busy" data-test="journal-older" @click="$emit('older')" />
    </div>
  </div>
</template>
