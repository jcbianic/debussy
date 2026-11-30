<script setup lang="ts">
// Orchestrator: the boards the Library offers (ADR 0093, D5), a kind of the page Library that this layer declares (`library` in its meta: the
// Library's selector offers it, counted, naming no brick). A board offered is seen on its screen of trust (written nowhere), then pulled with its
// dependencies at the versions shown, its repository slots named there; once pulled it joins the instance when this reloads. Read when shown, never polled: useBoardLibrary alone reads and acts.
import type { BoardPreview } from "../../utils/boardLibrary";

definePageMeta({ crumbs: [{ label: tk("board.library.parent"), to: "/library/skills" }, { label: tk("board.library.kind") }], library: { label: tk("board.library.kind"), order: 100, kinds: { board: tk("board.library.count") } } });
const { t } = useI18n();
const bar = useLibraryBar();
const lib = useBoardLibrary(bar.changed);
const shown = computed(() => (lib.offers.value ?? []).filter((o) => boardOfferMatch(o, bar.filter.value)));
const screen = ref<BoardPreview | null>(null);
const screening = ref(false);
const see = async (word: string, source: string) => { const shown = await lib.preview(word, source); if (shown) { screen.value = shown; screening.value = true; } };
const pull = async (repositories: Record<string, string>) => { if (screen.value && await lib.pull(screen.value, repositories)) screening.value = false; };
useHead({ title: () => t("board.library.kind") });
</script>

<template>
  <AppPage keep-tools>
    <template #title>{{ t("board.library.parent") }}</template>
    <template #tools><BaseLibraryBar v-bind="bar.props.value" v-on="bar.on" /></template>
    <BaseNotice v-if="lib.failure.value && !screening" tone="bad" icon="i-lucide-circle-alert" data-test="library-boards-error">{{ lib.failure.value }}</BaseNotice>
    <BaseLibraryEmpty v-if="lib.offers.value && bar.filtered.value && !shown.length" v-bind="bar.empty.value" v-on="bar.on" />
    <BoardLibraryBoards v-else-if="lib.offers.value" :offers="shown" :busy="lib.busy.value" @open="see" @source="bar.setSource" />
    <BaseEmpty v-else>{{ t("board.library.reading") }}</BaseEmpty>
    <BoardScreen v-model:open="screening" :screen="screen" :busy="lib.busy.value" :error="screening ? lib.failure.value : ''" @pull="pull" />
  </AppPage>
</template>
