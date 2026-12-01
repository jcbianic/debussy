<script setup lang="ts">
// Above what is typed to a board's steward, from a page that draws the board's workflow: the state chosen in the drawing, as a chip, which goes with the message (a cross lets it go), or the word that none is chosen. Presenter.
defineProps<{ about: { id: string; label: string } | null }>();
defineEmits<{ drop: [] }>();
const { t } = useI18n();
</script>

<template>
  <div class="board-talk__about" data-test="board-talk-about">
    <template v-if="about">
      <span class="board-talk__chip"><UIcon name="i-lucide-square" class="icon-s" />{{ t("board.talk.aboutChip", { label: about.label }) }}</span>
      <button type="button" class="board-talk__chip-drop" :aria-label="t('board.talk.aboutDrop', { label: about.label })" data-test="board-talk-about-drop" @click="$emit('drop')"><UIcon name="i-lucide-x" class="icon-s" /></button>
    </template>
    <small>{{ about ? t("board.talk.aboutHint") : t("board.talk.pickHint") }}</small>
  </div>
</template>
