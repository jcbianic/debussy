<script setup lang="ts">
// The section Types de carte: a row per type of the active definition, the file's order: its label and id, its path (the states it passes through over the board's), its Handler, its
// artifacts (their count, a link to their own section on the tab of this type), its decisions (the artifacts they are taken on, their options) and its journal kinds, and its line. Each cell is one
// block, so that a stacked row keeps its words together. Values are the view's. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ board: Pick<BoardView, "states" | "types">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number]; artifacts: [type: string] }>();
const { t } = useI18n();
// A decision's `on` are the artifact types it is taken on, not states: said by the labels of the type's artifacts.
const named = (ty: BoardView["types"][number], ids: readonly string[]) => ids.map((i) => { const a = ty.artifacts.find((x) => x.id === i); return a?.label || i; }).join(", ");
const cols = computed(() => ({ type: t("board.settings.types.type"), path: t("board.settings.types.path"), handler: t("board.settings.types.handler"), artifacts: t("board.settings.types.artifacts"), decisions: t("board.settings.types.decisions"), line: t("board.settings.types.line") }));
const line = (i: number) => boardLine(props.places, `types[${i}]`);
</script>

<template>
  <div class="board-table" role="region" :aria-label="t('board.settings.types.label')">
    <table class="board-t">
      <thead>
        <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="(ty, i) in board.types" :key="ty.id" :data-test="`board-type-${ty.id}`">
          <td :data-l="cols.type"><div><b data-key="types.label">{{ ty.label || ty.id }}</b> <small class="num" data-key="types.id">{{ ty.id }}</small></div></td>
          <td :data-l="cols.path"><div data-key="types.states" class="num">{{ t("board.settings.types.pathText", { n: ty.states.length, total: board.states.length }) }}</div></td>
          <td :data-l="cols.handler">
            <div data-key="types.handler"><NuxtLink v-if="ty.handler" :to="agentPath(ty.handler.agent)" class="board-link">{{ ty.handler.agent_name }}</NuxtLink><span v-else class="board-mute">—</span></div>
          </td>
          <td :data-l="cols.artifacts">
            <div><button v-if="ty.artifacts.length" type="button" class="board-link" data-test="board-type-artifacts" @click="$emit('artifacts', ty.id)">{{ t("board.settings.types.artifactsCount", { n: ty.artifacts.length }, ty.artifacts.length) }}</button><span v-else class="board-mute">—</span></div>
          </td>
          <td :data-l="cols.decisions">
            <div>
              <ul v-if="ty.decisions.length || ty.journal.length" class="board-list">
                <li v-for="d in ty.decisions" :key="d.id">
                  <b data-key="types.decisions.label">{{ d.label || d.id }}</b> <small class="num" data-key="types.decisions.id">{{ d.id }}</small>
                  <span class="board-tag" data-key="types.decisions.on">{{ t("board.settings.types.on", { artifacts: named(ty, d.on) }) }}</span>
                  <small data-key="types.decisions.options">{{ d.options.map((o) => o.label || o.id).join(" / ") }}</small>
                </li>
                <li v-for="j in ty.journal" :key="j.id">
                  <span data-key="types.journal.label">{{ j.label || j.id }}</span> <small class="num" data-key="types.journal.id">{{ j.id }}</small>
                  <span class="board-tag" data-key="types.journal.by">{{ j.by }}</span>
                </li>
              </ul>
              <span v-else class="board-mute">—</span>
            </div>
          </td>
          <td :data-l="cols.line"><div><BoardSettingsLine :line="line(i)" :linked="linked" @reveal="(l) => $emit('reveal', l)" /></div></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
