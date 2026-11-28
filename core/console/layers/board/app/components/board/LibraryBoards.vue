<script setup lang="ts">
// The instance's catalogue of boards (ADR 0093, D5): each board a source offers, with its state, its source and, once pulled, a link to the board. A
// source that moved since is a pill, nothing to choose. One offered is seen first, on the screen of trust, then pulled: « Voir et tirer » only asks
// the page to open it. Presenter: the page acts (useBoardLibrary).
import type { BoardOffer } from "../../utils/boardLibrary";

const props = defineProps<{ offers: BoardOffer[]; busy?: boolean }>();
defineEmits<{ open: [word: string, source: string]; source: [source: string] }>();
const { t } = useI18n();
const shown = computed(() => boardsOrdered(props.offers));
</script>

<template>
  <section class="skills-section" data-test="library-boards">
    <ul v-if="shown.length" class="skills-list" role="list">
      <li v-for="b in shown" :key="`${b.source}/${b.word}`" class="skills-row" data-test="library-board">
        <div class="skills-row__main">
          <NuxtLink v-if="b.board" :to="boardConfigPath(b.board)" class="agent-skill-name" data-test="library-board-link">{{ b.word }}</NuxtLink>
          <b v-else class="mono">{{ b.word }}</b>
          <span class="skills-row__meta">
            <BasePill :tone="b.state === 'pulled' ? 'ok' : 'neutral'">{{ b.state === "pulled" ? t("board.library.pulled") : t("board.library.offered") }}</BasePill>
            <BasePill v-if="b.update" tone="warn" outline data-test="library-board-update">{{ t("board.library.moved") }}</BasePill>
            <BaseLibraryBy v-if="b.source" :source="b.source" @source="$emit('source', $event)" />
          </span>
        </div>
        <UButton v-if="b.state === 'to_pull'" size="xs" icon="i-lucide-shield-check" :label="t('board.library.open')" :disabled="busy" data-test="library-board-open" @click="$emit('open', b.word, b.source)" />
      </li>
    </ul>
    <BaseEmpty v-else>{{ t("board.library.none") }}</BaseEmpty>
  </section>
</template>
