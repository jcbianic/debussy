<script setup lang="ts">
// The islands of a board's delivered (ADR 0111): a tile per theme, its name and its number of cards; one opened shows its cards, the latest first,
// each a link to its page. Which tile is open is the presenter's own state. Presenter.

defineProps<{ tiles: DeliveredTile[] }>();
const { t } = useI18n();
const { dayTime } = useFormat();
const open = ref("");   // the theme of the tile opened (a tile of no theme is "" too: none is open when `opened` says so)
const opened = ref(false);
const toggle = (theme: string) => {
  if (opened.value && open.value === theme) { opened.value = false; return; }
  open.value = theme;
  opened.value = true;
};
const isOpen = (theme: string) => opened.value && open.value === theme;
</script>

<template>
  <div class="delivered-islands" data-test="board-delivered-islands">
    <section v-for="tile in tiles" :key="tile.theme" class="delivered-tile" :data-tint="tile.tint" :data-open="isOpen(tile.theme) ? '' : undefined" data-test="delivered-tile">
      <button type="button" class="delivered-tile__head" :aria-expanded="isOpen(tile.theme)" :aria-label="t('board.delivered.list', { name: tile.name })" @click="toggle(tile.theme)">
        <span class="delivered-tile__name" data-test="delivered-tile-name">{{ tile.name }}</span>
        <b class="delivered-tile__count num" data-test="delivered-tile-count" :title="t('board.delivered.cards', { n: tile.count }, tile.count)">{{ tile.count }}</b>
      </button>
      <ul v-if="isOpen(tile.theme)" class="delivered-tile__cards">
        <li v-for="c in tile.cards" :key="c.id">
          <NuxtLink :to="cardPath({ id: c.id })" class="delivered-card" :title="`${t('board.delivered.cardNo', { n: c.id })} · ${c.title} · ${tile.name} · ${dayTime(c.delivered_at)}`" data-test="delivered-card">
            <span class="delivered-card__no num">{{ t('board.delivered.cardNo', { n: c.id }) }}</span>
            <span class="delivered-card__title">{{ c.title }}</span>
            <time class="delivered-card__at num" :datetime="c.delivered_at">{{ dayTime(c.delivered_at) }}</time>
          </NuxtLink>
        </li>
      </ul>
    </section>
  </div>
</template>
