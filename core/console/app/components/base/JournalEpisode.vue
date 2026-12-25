<script setup lang="ts">
// An episode of `<BaseJournal>`, a component of its own: a slice of a long journal (utils/fromTop.ts) draws its episodes alone, and a line that comes the one it joins.
import type { JournalAttachment, JournalEpisode, JournalLine, JournalWait } from "~/utils/journal";

const props = defineProps<{ episode: JournalEpisode; waits: readonly JournalWait[]; named: boolean; opened: boolean; replies: boolean; clock: () => number; lineTo?: (line: JournalLine) => string; fileTo?: (line: JournalLine) => string; attachmentTo?: (line: JournalLine, file: JournalAttachment) => string }>();
defineEmits<{ toggle: [id: number]; replies: [id: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const { hour } = useFormat();
const first = computed(() => props.episode.lines[0]!);
const last = computed(() => props.episode.lines[props.episode.lines.length - 1]!);
const span = computed(() => Date.parse(last.value.at) - Date.parse(first.value.at));
const fold = computed(() => journalFold(props.episode, tongue.value));
const tone = computed(() => journalEpisodeTone(props.episode));
const ownerText = computed(() => { const { kind, ref } = journalOwner(first.value); return kind === "card" ? t("shell.journal.cardOwner", { ref, name: first.value.owner_name }) : first.value.owner_name || ref; });
const waited = (w: JournalWait) => journalDuration(((w.open ? props.clock() : Date.parse(w.end)) - Date.parse(w.start)) / 1000, tongue.value);
const waitTexts = computed<string[]>((before) => keepSame(before, props.waits.map(waited)));
</script>

<template>
  <article class="journal-episode" data-test="journal-episode" :data-tone="tone || undefined" :data-thin="fold.thin || undefined" :data-wait="waits.length ? (waits.some((w) => w.open) ? 'open' : 'past') : undefined">
    <time class="journal-episode__time num" :datetime="last.at">{{ hour(last.at) }}<small v-if="span >= 120_000">{{ t('shell.journal.since', { hour: hour(first.at) }) }}</small></time>
    <span class="journal-episode__pastille" :data-tone="tone || undefined" :data-step="journalEpisodeStep(episode) ?? undefined" aria-hidden="true"><UIcon :name="journalEpisodeIcon(episode)" /></span>
    <div class="journal-episode__body">
      <template v-if="named">
        <NuxtLink v-if="lineTo?.(first)" :to="lineTo(first)" class="journal-episode__owner" data-test="journal-owner">{{ ownerText }}</NuxtLink>
        <span v-else class="journal-episode__owner" data-test="journal-owner">{{ ownerText }}</span>
      </template>
      <ol v-if="fold.items.length">
        <template v-for="(item, i) in fold.items" :key="i">
          <BaseJournalLine v-if="item.type === 'line'" :line="item.line" :file-to="fileTo" :attachment-to="attachmentTo" />
          <template v-else>
            <BaseJournalLine v-for="r in replies ? [...item.shown, ...item.more] : item.shown" :key="r.id" :line="r" :file-to="fileTo" :attachment-to="attachmentTo" />
            <li v-if="item.rest && !replies" class="journal-line__rest"><button type="button" @click="$emit('replies', episode.id)">{{ t('shell.journal.rest', { n: item.rest }) }}</button></li>
          </template>
        </template>
      </ol>
      <p v-for="(w, i) in waits" :key="w.start" class="journal-wait" :data-open="w.open || undefined" data-test="journal-wait"><UIcon name="i-lucide-clock" />{{ w.open ? t('shell.journal.waitOpen') : t('shell.journal.waitPast') }} {{ waitTexts[i] }}<template v-if="w.what.length"> · {{ w.what.join(", ") }}</template></p>
      <div v-if="fold.summary" class="journal-fold" data-test="journal-fold">
        <button type="button" class="journal-fold__toggle" :aria-expanded="opened" @click="$emit('toggle', episode.id)">
          <UIcon :name="opened ? 'i-lucide-chevron-down' : 'i-lucide-chevron-right'" /><span class="journal-fold__summary"><template v-for="(part, i) in fold.parts" :key="part"><template v-if="i"> · </template><span class="journal-fold__part">{{ part }}</span></template></span>
        </button>
        <div v-if="opened" class="journal-fold__open">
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
</template>
