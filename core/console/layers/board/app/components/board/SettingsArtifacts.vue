<script setup lang="ts">
// The section Artefacts: the artifacts each card type asks for, one tab a type in the file's order (all drawn, the others `hidden="until-found"`: ⌘F finds and opens them), the type's path under the tabs,
// and a table of its artifacts in the order the view serves (by group): the artifact with the marks of its form (server, captures and their axes, optional, interactive unless it never is, the recipe it
// cites), its description (folded when long; a missing one is said), and its line in the file (`index` is its rank among the type's tables, not its place in this table). Values are the view's. Presenter.
import type { BoardView } from "../../utils/boards";
import { artifactMarks, type ArtifactMark } from "../../utils/boardArtifacts.ts";

type Type = BoardView["types"][number];
const props = defineProps<{ board: Pick<BoardView, "states" | "types" | "artifacts_first">; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const tab = defineModel<string>("tab", { default: "" });
const { t } = useI18n();
const cols = computed(() => ({ artifact: t("board.settings.artifacts.artifact"), rank: t("board.settings.artifacts.rank"), description: t("board.settings.artifacts.description"), requirement: t("board.settings.artifacts.requirement"), line: t("board.settings.artifacts.line") }));
const chosen = computed(() => (props.board.types.some((x) => x.id === tab.value) ? tab.value : props.board.types[0]?.id));
const options = computed(() => props.board.types.map((x) => ({ id: x.id, label: x.label || x.id, tag: String(x.artifacts.length) })));
const path = (ty: Type) => ty.states.map((id) => props.board.states.find((s) => s.id === id)?.label || id).join(" → ");
const bare = (ty: Type) => ty.artifacts.filter((a) => !a.description).length;
// The artifacts of a type by group, in the order served (a group is where its first artifact stands); the ungrouped come under no heading.
const grouped = (ty: Type) => {
  const groups = new Map<string, Type["artifacts"]>();
  for (const a of ty.artifacts) groups.set(a.group, [...(groups.get(a.group) ?? []), a]);
  return [...groups].map(([group, artifacts]) => ({ group, artifacts }));
};
// An artifact's rank among the ranked types this tab declares (no gap for one it does not), and where it comes from; unranked, the course's order holds.
const rank = (ty: Type, id: string) => {
  const own = props.board.artifacts_first.filter((r) => ty.artifacts.some((a) => a.id === r.type));
  const at = own.findIndex((r) => r.type === id);
  if (at < 0) return `— · ${t("board.settings.artifacts.origin.course")}`;
  return `${at + 1} · ${own[at]!.origin === "board" ? t("board.settings.artifacts.origin.board") : t("board.settings.artifacts.origin.instance")}`;
};
const at = (m: ArtifactMark) => ("states" in m ? m.states.join(", ") : "");
// A mark's words, and its tone for the two that oblige (required, a decision); the rest are neutral.
const said = (m: ArtifactMark) => {
  if (m.kind === "decision") {
    const words = m.verdict ? t("board.settings.artifacts.verdict", { label: m.label, states: at(m) }) : t("board.settings.artifacts.decision", { label: m.label, states: at(m) });
    return m.ifDeposited ? t("board.settings.artifacts.ifDeposited", { mark: words }) : words;
  }
  if (m.kind === "required") return t("board.settings.artifacts.required", { states: at(m) });
  if (m.kind === "demandable") return t("board.settings.artifacts.demandable", { states: at(m) });
  return m.kind === "optional" ? t("board.settings.artifacts.optional") : t("board.settings.artifacts.noRequirement");
};
const tone = (m: ArtifactMark) => (m.kind === "required" ? "ok" : m.kind === "decision" ? "warn" : undefined);
const line = (i: number, a: Type["artifacts"][number]) => boardLine(props.places, `types[${i}].artifacts[${a.index}]`);
</script>

<template>
  <div data-test="board-artifacts">
    <BaseSegmented v-if="board.types.length" :model-value="chosen!" :options="options" :label="t('board.settings.artifacts.tabs')" @update:model-value="tab = $event" />
    <p class="board-settings__hint" data-test="board-artifacts-legend">{{ t("board.settings.artifacts.legend") }}</p>
    <p class="board-settings__hint" data-test="board-artifacts-rank-legend">{{ t("board.settings.artifacts.rankLegend") }}</p>
    <div v-for="(ty, i) in board.types" :key="ty.id" :hidden.attr="ty.id === chosen ? undefined : 'until-found'" :data-test="`board-artifacts-${ty.id}`" @beforematch="tab = ty.id">
      <p class="board-settings__hint" data-test="board-artifacts-path">{{ path(ty) }}</p>
      <p class="board-settings__hint" data-test="board-artifacts-counts">{{ t("board.settings.artifacts.count", { n: ty.artifacts.length }, ty.artifacts.length) }} · {{ t("board.settings.artifacts.bare", { n: bare(ty) }, bare(ty)) }}</p>
      <div v-if="ty.artifacts.length" class="board-table" role="region" :aria-label="t('board.settings.artifacts.label', { type: ty.label || ty.id })">
        <table class="board-t">
          <thead>
            <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
          </thead>
          <tbody v-for="g in grouped(ty)" :key="g.group">
            <tr v-if="g.group" class="board-t__group"><th colspan="5" scope="colgroup" data-key="types.artifacts.group">{{ g.group }}</th></tr>
            <tr v-for="a in g.artifacts" :key="a.id" :data-test="`board-artifact-${ty.id}-${a.id}`">
              <td :data-l="cols.artifact">
                <div>
                  <b data-key="types.artifacts.label">{{ a.label || a.id }}</b> <small class="num" data-key="types.artifacts.id">{{ a.id }}</small>
                  <span v-if="a.form" class="board-tag" data-key="types.artifacts.form">{{ a.form === "server" ? t("board.settings.types.server") : a.form === "captures" ? t("board.settings.types.captures") : a.form }}</span>
                  <span v-if="Object.keys(a.axes).length" class="board-tag" data-key="types.artifacts.axes">{{ t("board.settings.types.axes", { n: Object.keys(a.axes).length }, Object.keys(a.axes).length) }}</span>
                  <span v-if="a.optional" class="board-tag" data-key="types.artifacts.optional">{{ t("board.settings.types.optional") }}</span>
                  <span v-if="a.interactive && a.interactive !== 'never'" class="board-tag" data-key="types.artifacts.interactive">{{ a.interactive === "optional" ? t("board.settings.types.interactiveOptional") : t("board.settings.types.interactive") }}</span>
                  <code v-if="a.recipe" data-key="types.artifacts.recipe">{{ a.recipe }}</code>
                </div>
              </td>
              <td :data-l="cols.rank"><div data-key="artifacts.first">{{ rank(ty, a.id) }}</div></td>
              <td :data-l="cols.description">
                <div data-key="types.artifacts.description">
                  <BoardDescription v-if="a.description" :text="a.description" :limit="90" />
                  <span v-else class="board-mute">{{ t("board.settings.artifacts.noDescription") }}</span>
                </div>
              </td>
              <td :data-l="cols.requirement">
                <div class="board-marks">
                  <span v-for="(m, k) in artifactMarks(a)" :key="k" class="board-tag" :data-mark="m.kind" :data-tone="tone(m)">{{ said(m) }}</span>
                </div>
              </td>
              <td :data-l="cols.line"><div><BoardSettingsLine :line="line(i, a)" :linked="linked" @reveal="(l) => $emit('reveal', l)" /></div></td>
            </tr>
          </tbody>
        </table>
      </div>
      <p v-else class="board-mute" data-test="board-artifacts-none">{{ t("board.settings.artifacts.none") }}</p>
    </div>
  </div>
</template>
