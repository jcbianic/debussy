<script setup lang="ts">
// The section Dépôts (ADR 0056): each repository the board moves its cards forward, with its keys as the view says them (its id, its owner/name, its role, whether it is the default one), each on the line the file writes it on or
// « par défaut »: the Product of the instance, which a file that names none gets, has no line, and says it is the Product's. The clones on this machine, which the page acts on, come after, lent by the page. Presenter.
import type { BoardView } from "../../utils/boards";

const props = defineProps<{ repositories: BoardView["repositories"]; places: Record<string, number> | null; linked: boolean }>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
// The Product named by no file has no table: its keys are by default, whatever the file says of the others.
const line = (i: number, key: string) => (props.repositories[i]!.product ? 0 : boardLine(props.places, `repositories[${i}].${key}`));
</script>

<template>
  <ul class="board-settings__entries">
    <li v-for="(r, i) in repositories" :key="r.id" class="board-settings__entry" :data-test="`board-settings-repository-${r.id}`">
      <dl class="board-settings__rows">
        <BoardSetting data-key="repositories.id" :label="t('board.settings.repositories.id')" :value="r.id" source="file" :line="line(i, 'id')" :linked="linked" :fallback="t('board.settings.repositories.idDefault')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="repositories.repository" :label="t('board.settings.repositories.repository')" :value="r.repository + (r.product ? t('board.repositoryFacts.product') : '')" source="file" :line="line(i, 'repository')" :linked="linked" :fallback="t('board.settings.repositories.repositoryDefault')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="repositories.role" :label="t('board.settings.repositories.role')" :value="r.role || t('board.settings.identity.none')" source="file" :line="line(i, 'role')" :linked="linked" :fallback="t('board.settings.repositories.roleDefault')" @reveal="(l) => $emit('reveal', l)" />
        <BoardSetting data-key="repositories.default" :label="t('board.settings.repositories.default')" :value="r.default ? t('board.settings.identity.yes') : t('board.settings.identity.no')" source="file" :line="line(i, 'default')" :linked="linked" :fallback="t('board.settings.repositories.defaultDefault')" @reveal="(l) => $emit('reveal', l)" />
      </dl>
    </li>
  </ul>
</template>
