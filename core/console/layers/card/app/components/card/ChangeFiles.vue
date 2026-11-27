<script setup lang="ts">
// The changed files of one repository, as the groups the reading gives them (card 201): a head each (its name, its lines added and removed), which folds
// the group, and a row per file: created or modified, its folder (not when grouped by folder), its name, the comments sent and queued on it and its
// lines. The open one is lit; a click chooses another (`select`, with the file's key). A group folded shows its head alone. A mark by each file says
// whether it is seen and asks to turn it over (`act`, `{ seen, on }`) without choosing it; each head counts the files seen.
import type { CardDiffBy, CardDiffGroup } from "../../utils/cardDiffContents";
import type { CardDiffAct } from "../../utils/cardDiffMove";
import type { CardChange } from "../../utils/cards";

const { t } = useI18n();
const label = useLabel();
defineProps<{ groups: readonly CardDiffGroup[]; by: CardDiffBy; selected: CardChange | null }>();
const emit = defineEmits<{ select: [key: string]; act: [a: CardDiffAct] }>();
</script>

<template>
  <div class="card-files" data-test="card-files">
    <section v-for="g in groups" :key="g.fold" class="card-group" :data-kind="g.kind" :data-folded="g.folded || undefined" data-test="card-group">
      <button type="button" class="card-group__head" :aria-expanded="!g.folded" :title="g.title || undefined" data-test="card-group-head" @click="emit('act', { fold: g.fold })">
        <UIcon :name="g.folded ? 'i-lucide-chevron-right' : 'i-lucide-chevron-down'" aria-hidden="true" />
        <b>{{ g.label ? label(g.label) : g.name }}</b>
        <span class="card-group__seen num" :title="t('card.changes.seenGroup', { seen: g.seen, n: g.entries.length }, g.seen)" :data-done="g.seen === g.entries.length || undefined" data-test="card-group-seen">{{ g.seen }}/{{ g.entries.length }}</span>
        <span class="card-group__n num"><i class="card-add">+{{ g.added }}</i> <i class="card-del">−{{ g.removed }}</i></span>
      </button>
      <ul v-if="!g.folded" role="list">
        <li v-for="e in g.entries" :key="cardChangeKey(e.change)" class="card-changed-row" :data-seen="e.seen || undefined">
          <button type="button" class="card-read" role="checkbox" :aria-checked="e.seen" :title="e.seen ? t('card.changes.seenUnmark', { name: cardFileName(e.change.path).name }) : t('card.changes.seenMark', { name: cardFileName(e.change.path).name })" :aria-label="t('card.changes.seen') + ' : ' + cardFileName(e.change.path).name" data-test="card-change-seen" @click="emit('act', { seen: e.change.path, on: !e.seen })">
            <UIcon :name="e.seen ? 'i-lucide-circle-check' : 'i-lucide-circle'" aria-hidden="true" />
          </button>
          <button type="button" class="card-changed" :aria-current="e.change === selected || undefined" data-test="card-change" @click="emit('select', cardChangeKey(e.change))">
            <UIcon :name="e.change.kind === 'write' ? 'i-lucide-file-plus' : 'i-lucide-pencil'" class="card-changed__icon" :title="label(e.change.kind === 'write' ? tk('card.changes.write') : tk('card.changes.edit'))" :data-kind="e.change.kind" data-test="card-change-kind" />
            <span class="card-changed__name"><small v-if="by !== 'folder' && e.parent" class="mono" data-test="card-change-parent">{{ e.parent }}</small><b>{{ cardFileName(e.change.path).name }}</b></span>
            <span v-if="e.sent" class="card-changed__sent" :title="t('card.files.sent', { n: e.sent }, e.sent)" data-test="card-change-sent">{{ e.sent }}</span>
            <span v-if="e.queued.length" class="card-changed__badge" :title="t('card.files.pending', { n: e.queued.length })" data-test="card-change-pending">{{ e.queued.length }}</span>
            <span class="card-changed__n num"><i class="card-add">+{{ e.change.added }}</i> <i class="card-del">−{{ e.change.removed }}</i></span>
          </button>
        </li>
      </ul>
    </section>
  </div>
</template>
