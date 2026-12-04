<script setup lang="ts">
// The section Dépôts (ADR 0056): a row per repository the board moves its cards forward (ADR 0056): its id and owner/name (the default one marked), its role, and its clone on this machine (there or not, and where: an agent clones it, not Debussy),
// with its line. The Product of the instance, which a file that names none gets, has no line, and says it is by default. A clone absent makes its row, and the family, to look at. The form to designate another path is the page's, under the table. Presenter.
import type { BoardClone, BoardView } from "../../utils/boards";

const props = defineProps<{ repositories: BoardView["repositories"]; clones: readonly BoardClone[]; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
const tongue = useTongue();
const cols = computed(() => ({ repository: t("board.settings.repositories.col"), role: t("board.settings.repositories.role"), clone: t("board.settings.repositories.cloneCol"), line: t("board.settings.repositories.line") }));
const cloneOf = (id: string) => props.clones.find((c) => c.repository === id);
const line = (i: number) => (props.repositories[i]!.product ? 0 : boardLine(props.places, `repositories[${i}]`));
</script>

<template>
  <div class="board-table" role="region" :aria-label="t('board.settings.repositories.label')">
    <table class="board-t">
      <thead>
        <tr><th v-for="(c, k) in cols" :key="k" scope="col">{{ c }}</th></tr>
      </thead>
      <tbody>
        <tr v-for="(r, i) in repositories" :key="r.id" :data-test="`board-settings-repository-${r.id}`" :data-tone="cloneOf(r.id) && !cloneOf(r.id)!.present ? 'warn' : undefined">
          <td :data-l="cols.repository">
            <div>
              <b data-key="repositories.id">{{ r.id }}</b>
              <span v-if="r.default" class="board-tag" data-key="repositories.default">{{ t("board.settings.byDefault") }}</span>
              <span v-if="r.outgoing" class="board-tag" data-key="repositories.outgoing">{{ t("board.settings.outgoing") }}</span>
              <span v-if="r.product" class="board-tag">{{ t("board.settings.defaultTag") }}</span>
              <small data-key="repositories.repository">{{ r.repository }}<template v-if="r.product">{{ t("board.repositoryFacts.product") }}</template></small>
            </div>
          </td>
          <td :data-l="cols.role"><div data-key="repositories.role">{{ r.role || "—" }}</div></td>
          <td :data-l="cols.clone">
            <div v-if="cloneOf(r.id)">
              <span class="board-tag" :data-tone="cloneOf(r.id)!.present ? 'ok' : 'warn'" data-test="board-clone">{{ cloneOf(r.id)!.present ? t("board.settings.repositories.present") : t("board.settings.repositories.absent") }}</span>
              <small v-if="cloneOf(r.id)!.path" class="mono" data-test="board-clone-path-shown">{{ cloneOf(r.id)!.path }}</small>
              <small>{{ boardCloneText(cloneOf(r.id)!, tongue) }}</small>
            </div>
            <div v-else><span class="board-mute">—</span></div>
          </td>
          <td :data-l="cols.line"><div><BoardSettingsLine :line="line(i)" :linked="linked" @reveal="(l) => $emit('reveal', l)" /></div></td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
