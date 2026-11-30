<script setup lang="ts">
// The dock of the page's sections: the families again, small, once the grids have scrolled away: a chip per family (its icon, its figure, a dot when it is to look at or in
// error), the one of the section on screen current and naming itself, the others naming themselves in their title and their label. It docks under the page's header
// (`page-dock`) and scrolls on its own when it overflows. A separator sets the families read across apart from the file's. Presenter: the page says when it shows, and which is current.
import type { BoardFamily } from "../../utils/boardSettings";

defineProps<{ families: BoardFamily[]; current?: string; shown?: boolean }>();
defineEmits<{ goto: [id: string] }>();
const { t } = useI18n();
const label = useLabel();
const def = (id: string) => BOARD_FAMILIES.find((f) => f.id === id)!;
const name = (id: string) => label(def(id).label);
const status = (f: BoardFamily) => label(BOARD_STATUS_LABEL[f.status]);
const elsewhere = (id: string) => def(id).tables.length === 0;
</script>

<template>
  <div class="board-toc-wrap page-dock">
    <nav class="board-toc" :aria-label="t('board.settings.toc.label')" :data-shown="shown || undefined" data-test="board-toc">
      <template v-for="(f, i) in families" :key="f.id">
        <span v-if="elsewhere(f.id) && i > 0 && !elsewhere(families[i - 1]!.id)" class="board-toc__sep" aria-hidden="true" />
        <a :href="`#board-settings-${f.id}`" class="board-chip" :data-status="f.status" :aria-current="current === f.id ? 'true' : undefined" :title="`${name(f.id)} — ${status(f)}`" :aria-label="`${name(f.id)}, ${status(f)}`" :data-test="`board-toc-${f.id}`" @click.prevent="$emit('goto', f.id)">
          <UIcon :name="def(f.id).icon" class="icon-s" aria-hidden="true" />
          <span class="board-chip__n num">{{ typeof f.figure.value === "number" ? f.figure.value : "" }}</span>
          <span v-if="current === f.id" class="board-chip__label">{{ name(f.id) }}</span>
          <i v-if="f.status === 'warn' || f.status === 'bad'" class="board-chip__dot" aria-hidden="true" />
        </a>
      </template>
    </nav>
  </div>
</template>
