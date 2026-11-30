<script setup lang="ts">
// The way to designate another path for the clone of each of the board's repositories, folded under the table of its section Dépôts (which says where each clone is, and whether it is there: an agent clones it, not Debussy). A post's board has none: its page shows its identity alone (ADR 0051). Presenter: the page holds the paths typed (v-model:paths, by repository) and acts.
import type { BoardClone } from "../../utils/boards";

const props = defineProps<{ clones: BoardClone[]; busy: boolean; failure: string }>();
const paths = defineModel<Record<string, string>>("paths", { required: true });
defineEmits<{ designate: [repository: string] }>();
const { t } = useI18n();
const type = (repository: string, value: string | number) => { paths.value = { ...paths.value, [repository]: String(value) }; };
</script>

<template>
  <div v-if="clones.length" class="form-stack board-clones" data-test="board-clones">
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-clone-error">{{ failure }}</BaseNotice>
    <div v-for="c in clones" :key="c.repository" class="form-stack" data-test="board-clone-block" :data-repository="c.repository">
      <details class="board-designate" data-test="board-clone-designate-fold">
        <summary>{{ clones.length > 1 ? t("board.repository.designateOther", { repository: c.repository }) : t("board.repository.designateOne") }}</summary>
        <form class="form-stack" @submit.prevent="$emit('designate', c.repository)">
          <UFormField :label="t('board.repository.designate')" :help="t('board.repository.designateHelp')">
            <UInput :model-value="paths[c.repository] ?? ''" size="sm" class="field-wide" :placeholder="t('board.repository.pathPlaceholder')" data-test="board-clone-path" @update:model-value="(v) => type(c.repository, v)" />
          </UFormField>
          <div><UButton type="submit" size="sm" color="neutral" variant="outline" :label="t('board.repository.designateButton')" :loading="busy" data-test="board-clone-designate" /></div>
        </form>
      </details>
    </div>
  </div>
</template>
