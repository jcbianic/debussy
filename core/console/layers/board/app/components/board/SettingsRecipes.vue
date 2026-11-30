<script setup lang="ts">
// The section Recettes (ADR 0099): each recipe the file names, with its keys as the view says them (its label, its command, its folder, its repository, the seconds a server it launches has to answer, its skill), each on the line the
// file writes it on or « par défaut » with what the default does, and the artifacts that cite it (`artifact_label (type_label)`). Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ recipes: BoardView["recipes"]; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const line = (i: number, key: string) => boardLine(props.places, `recipes[${i}].${key}`);
</script>

<template>
  <ul class="board-settings__entries" data-test="board-recipes">
    <li v-for="(r, i) in recipes" :key="r.id" class="board-settings__entry" :data-test="`board-settings-recipe-${r.id}`">
      <h4 class="board-settings__sub" data-test="board-recipe">{{ r.label }} <small class="num">{{ r.id }}</small></h4>
      <dl class="board-settings__rows">
        <BoardSetting data-key="recipes.id" :label="t('board.settings.recipes.id')" :value="r.id" source="file" :line="line(i, 'id')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="recipes.label" :label="t('board.settings.recipes.label')" :value="r.label" source="file" :line="line(i, 'label')" :linked="linked" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="recipes.run" :label="t('board.settings.recipes.run')" source="file" :line="line(i, 'run')" :linked="linked" @reveal="(l) => $emit('reveal', l)">
          <code class="mono board-recipes__run" data-test="board-recipe-run">{{ r.argv.join(" ") }}</code>
        </BoardSetting>
        <BoardSetting data-key="recipes.cwd" :label="t('board.settings.recipes.cwd')" :value="r.cwd" source="file" :line="line(i, 'cwd')" :linked="linked" :fallback="t('board.settings.recipes.cwdDefault')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="recipes.repository" :label="t('board.settings.recipes.repository')" :value="r.repository" source="file" :line="line(i, 'repository')" :linked="linked" :fallback="t('board.settings.recipes.repositoryDefault')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="recipes.ready" :label="t('board.settings.recipes.ready')" :value="r.ready ? t('board.settings.recipes.seconds', { n: r.ready }) : ''" source="file" :line="line(i, 'ready')" :linked="linked" :fallback="t('board.settings.recipes.readyDefault')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="recipes.skill" :label="t('board.settings.recipes.skill')" :value="r.skill" source="file" :line="line(i, 'skill')" :linked="linked" :fallback="t('board.settings.recipes.skillDefault')" @reveal="(l) => $emit('reveal', l)" />
      </dl>
      <p class="board-none" data-test="board-recipe-cited">{{ t("board.settings.recipes.citedBy") }} {{ r.cited_by.map((u) => `${u.artifact_label} (${u.type_label})`).join(", ") }}</p>
    </li>
  </ul>
</template>
