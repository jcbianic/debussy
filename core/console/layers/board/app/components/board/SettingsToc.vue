<script setup lang="ts">
// The contents of the page's sections: sticky, a link to each family's section with its pastille; on a narrow screen it scrolls on its own, never the page. Presenter.
import type { BoardFamily } from "../../utils/boardSettings";

defineProps<{ families: BoardFamily[] }>();
defineEmits<{ goto: [id: string] }>();
const { t } = useI18n();
const label = useLabel();
const text = (id: string) => label(BOARD_FAMILIES.find((f) => f.id === id)!.label);
</script>

<template>
  <nav class="board-toc" :aria-label="t('board.settings.toc.label')" data-test="board-toc">
    <a v-for="f in families" :key="f.id" :href="`#board-settings-${f.id}`" class="board-toc__link" :data-status="f.status" :data-test="`board-toc-${f.id}`" @click.prevent="$emit('goto', f.id)">
      <span class="board-tile__dot" role="img" :aria-label="label(BOARD_STATUS_LABEL[f.status])" />
      {{ text(f.id) }}
    </a>
  </nav>
</template>
