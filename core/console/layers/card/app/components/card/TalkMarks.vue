<script setup lang="ts">
// The deposits of the card in the thread of its handler, at the anchor the domain gave them (`card.marks`): for each, the line « HH:MM · {who} a déposé » then its encart,
// compact: the icon of its form, the label of its type, its file or files (each a link on its own), `vN` and a note (first version, what it replaces, what replaced it, pruned).
// A click opens that version on that file (`cardMarkLinks`); a mark that a later version replaced leads to the latest. Presenter: the marks come already placed, it filters and draws nothing else.
import type { CardView } from "../../utils/cards";
import type { CardTalkMark } from "../../utils/cardTalk";

const { t } = useI18n();
const { hour } = useFormat();
defineProps<{ marks: readonly CardTalkMark[]; card: Pick<CardView, "id"> }>();
const key = (m: CardTalkMark) => `${m.kind}:${m.type}:${m.version}:${m.actor}:${m.files[0]?.id ?? m.message}`;
</script>

<template>
  <div v-if="marks.length" class="card-talk-marks" data-test="card-marks">
    <div v-for="m in marks" :key="key(m)" class="card-talk-mark" :data-kind="m.kind" :data-type="m.type" :data-state="m.state">
      <p v-if="m.kind === 'deposit'" class="jline" data-test="card-mark-line"><time>{{ hour(m.at) }}</time><UIcon name="i-lucide-upload" class="icon-s" /><span class="jline__what"><b>{{ m.actor_name }}</b> {{ t("card.marks.deposited") }}</span></p>
      <div class="enc" data-test="card-mark" :data-kind="m.kind" :data-type="m.type" :data-state="m.state">
        <span class="enc__ico"><UIcon :name="formIconClass(m.form)" /></span>
        <span class="enc__kind">{{ m.label }}</span>
        <template v-for="f in cardMarkLinks(card, m).files" :key="f.id">
          <NuxtLink v-if="f.to" :to="f.to" class="enc__title" data-test="card-mark-file">{{ f.name }}</NuxtLink>
          <span v-else class="enc__title" data-pruned>{{ f.name }}<small class="enc__note"> · {{ t("card.marks.pruned") }}</small></span>
        </template>
        <NuxtLink v-if="m.kind === 'cite' && cardMarkLinks(card, m).open" :to="cardMarkLinks(card, m).open!" class="enc__title" data-test="card-mark-open">{{ t("card.marks.cited") }}</NuxtLink>
        <span v-if="m.version" class="enc__ver">{{ t("card.marks.version", { n: m.version }) }}</span>
        <span class="enc__note" data-test="card-mark-note">
          <template v-if="cardMarkNote(m).kind === 'first'">{{ t("card.marks.first") }}</template>
          <template v-else-if="cardMarkNote(m).kind === 'replaces'">{{ t("card.marks.replaces", { n: cardMarkNote(m).n }) }}</template>
          <NuxtLink v-else-if="cardMarkNote(m).kind === 'replaced' && cardMarkLinks(card, m).latest" :to="cardMarkLinks(card, m).latest!">{{ t("card.marks.replaced", { n: cardMarkNote(m).n }) }}</NuxtLink>
          <template v-else-if="cardMarkNote(m).kind === 'absent'">{{ t("card.marks.absent") }}</template>
          <template v-else-if="cardMarkNote(m).kind === 'missing'">{{ t("card.marks.missing") }}</template>
          <template v-else-if="cardMarkNote(m).kind === 'replaced'">{{ t("card.marks.replaced", { n: cardMarkNote(m).n }) }}</template>
        </span>
      </div>
    </div>
  </div>
</template>
