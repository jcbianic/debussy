<script setup lang="ts">
// The recipes a board names (ADR 0099), in its rail: each with its label, its command, its folder, the seconds a server it launches has to
// answer and the artifacts that cite it, as `artifact_label (type_label)`. Presenter.
import type { BoardView } from "../../utils/boards";
const { t } = useI18n();
defineProps<{ recipes: BoardView["recipes"] }>();
</script>

<template>
  <ul class="board-recipes" data-test="board-recipes">
    <li v-for="r in recipes" :key="r.id" data-test="board-recipe">
      <strong>{{ r.label }}</strong>
      <code class="mono board-recipes__run" data-test="board-recipe-run">{{ r.argv.join(" ") }}</code>
      <small v-if="r.cwd || r.ready" data-test="board-recipe-where">
        <span v-if="r.cwd" data-test="board-recipe-cwd">{{ t("board.recipes.cwd", { cwd: r.cwd }) }}</span><template v-if="r.cwd && r.ready"> · </template><span v-if="r.ready" data-test="board-recipe-ready">{{ t("board.recipes.ready", { n: r.ready }) }}</span>
      </small>
      <small data-test="board-recipe-cited">{{ t("board.recipes.citedBy", { by: r.cited_by.map((u) => `${u.artifact_label} (${u.type_label})`).join(", ") }) }}</small>
    </li>
  </ul>
</template>
