<script setup lang="ts">
import type { JournalAttachment, JournalDigest, JournalDigestDay, JournalEpisode, JournalLine, JournalWait, JournalWho } from "~/utils/journal";

type Day = { day: string; label: string; stats?: JournalDigestDay; episodes: { e: JournalEpisode; waits: JournalWait[] }[] };

const props = withDefaults(defineProps<{ lines: readonly JournalLine[]; clock: () => number; scope: string; owner?: boolean; digest?: JournalDigest; lineTo?: (line: JournalLine) => string; fileTo?: (line: JournalLine) => string; attachmentTo?: (line: JournalLine, file: JournalAttachment) => string; more?: boolean; busy?: boolean; failure?: string; empty?: string }>(), {
  owner: true, digest: undefined, lineTo: undefined, fileTo: undefined, attachmentTo: undefined, more: false, busy: false, failure: "", empty: undefined,
});
const { t } = useI18n();
const tongue = useTongue();
const { zone } = useFormat();
const docked = underHead();
const who = defineModel<JournalWho>("who", { default: "all" });
defineEmits<{ older: [] }>();
const WHO = computed<{ id: JournalWho; label: string }[]>(() => [{ id: "all", label: t("shell.journal.who.all") }, { id: "director", label: t("shell.journal.who.director") }]);
const waitsOf = computed(() => (props.digest ? journalWaits(props.digest) : new Map<string, JournalWait[]>()));
const maxHour = computed(() => Math.max(0, ...(props.digest?.days.flatMap((x) => x.hours) ?? [])));
/** The page's clock held still within the reader's day: the days' names (« Aujourd'hui », « Hier ») move with the day alone, so a tick draws no day again. */
const dayNow = computed((before?: number) => { const n = props.clock(); return before !== undefined && dayOf(before, zone.value) === dayOf(n, zone.value) ? before : n; });
/** A day and an episode that say what they said are the ones already drawn: a line that comes, or the digest once it answers, draws again those it changes. */
const days = computed<Day[]>((before) => keepSame(before, journalDays(props.lines, dayNow.value, zone.value, tongue.value).map((d) => ({
  ...d, stats: props.digest?.days.find((x) => x.day === d.day), episodes: d.episodes.map((e) => ({ e, waits: journalEpisodeWaits(e, waitsOf.value.get(e.owner)) })),
}))));
const episodes = computed(() => days.value.flatMap((d) => d.episodes));
const drawn = fromTop(() => episodes.value.length, { first: 24 });
const shown = computed(() => firstRows(days.value, "episodes", drawn.value));
const folded = computed(() => episodes.value.filter((x) => x.e.lines.some((l) => l.weight === "trace")).map((x) => x.e.id));   // those `journalFold` gives a summary
const opened = reactive(new Set<number>());
const repliesOpen = reactive(new Set<number>());
const allOpen = computed(() => folded.value.length > 0 && folded.value.every((id) => opened.has(id)));
const toggle = (id: number) => { if (!opened.delete(id)) opened.add(id); };
const toggleAll = () => { const close = allOpen.value; for (const id of folded.value) { if (close) opened.delete(id); else opened.add(id); } };
</script>

<template>
  <div ref="docked" class="journal" data-test="journal">
    <div class="journal__bar">
      <BaseSegmented v-model="who" :options="WHO" :label="t('shell.journal.who.label')" />
      <slot name="filters" />
      <UButton v-if="folded.length" size="sm" color="neutral" variant="ghost" :icon="allOpen ? 'i-lucide-chevrons-down-up' : 'i-lucide-chevrons-up-down'" :label="allOpen ? t('shell.journal.foldAll') : t('shell.journal.unfoldAll')" @click="toggleAll" />
    </div>
    <BaseEmpty v-if="!lines.length">{{ busy ? t('shell.journal.reading') : who === "director" ? t('shell.journal.emptyDirector') : (empty ?? t('shell.journal.empty')) }}</BaseEmpty>
    <section v-for="d in shown" :key="d.day" class="journal__day" data-test="journal-day" :data-day="d.day">
      <header class="journal__dayhead">
        <h3>{{ d.label }}</h3>
        <template v-if="d.stats"><BaseJournalHeat :hours="d.stats.hours" :max="maxHour" /><BaseJournalFacts :day="d.stats" /></template>
      </header>
      <BaseJournalEpisode v-for="{ e, waits } in d.episodes" :key="e.id" :episode="e" :waits="waits" :named="owner && e.owner !== scope" :opened="opened.has(e.id)" :replies="repliesOpen.has(e.id)" :clock="clock"
                          :line-to="lineTo" :file-to="fileTo" :attachment-to="attachmentTo" @toggle="toggle" @replies="repliesOpen.add($event)" />
    </section>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div v-if="more" class="journal__more">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-history" :label="t('shell.journal.older')" :loading="busy" data-test="journal-older" @click="$emit('older')" />
    </div>
  </div>
</template>
