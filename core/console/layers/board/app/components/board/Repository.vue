<script setup lang="ts">
// The board's repositories (its file's, or the instance's Product; the former key to migrate said) and the clone of each on this machine: where it is,
// whether it is there (an agent clones it, not Debussy), a way to designate another path (empty: in the runtime); none for a post's board, which
// the core refuses a repository (ADR 0051). Presenter: the page holds the paths typed (v-model:paths, by repository) and acts.
import type { BoardClone, BoardView } from "../../utils/boards";

const props = defineProps<{ board: BoardView; clones: BoardClone[]; busy: boolean; failure: string }>();
const paths = defineModel<Record<string, string>>("paths", { required: true });
defineEmits<{ designate: [repository: string] }>();
const KEY = "repository", TABLE = "[board]";   // names of the file's grammar, not words
const { t } = useI18n();
const tongue = useTongue();
const facts = computed(() => [
  ...boardRepositoryFacts(props.board, tongue.value),
  ...props.clones.map((c) => ({ label: props.clones.length > 1 ? t("board.repository.cloneOf", { repository: c.repository }) : t("board.repository.clone"), value: c.path, mono: true })),
]);
const type = (repository: string, value: string | number) => { paths.value = { ...paths.value, [repository]: String(value) }; };
</script>

<template>
  <BaseFold v-if="!boardIsPost(board)" name="board-rail-repository" :title="t('board.repository.title')" icon="i-lucide-git-branch">
    <BaseFacts :facts="facts" data-test="board-repository" />
    <BaseNotice v-if="board.migration" tone="warn" icon="i-lucide-triangle-alert" data-test="board-migration">
      <i18n-t keypath="board.repository.migration"><template #key><code>{{ KEY }}</code></template><template #table><code>{{ TABLE }}</code></template></i18n-t>
      <pre>{{ board.migration }}</pre>
    </BaseNotice>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="board-clone-error">{{ failure }}</BaseNotice>
    <div v-for="c in clones" :key="c.repository" class="form-stack" data-test="board-clone-block" :data-repository="c.repository">
      <p v-if="clones.length > 1"><b>{{ c.repository }}</b></p>
      <p class="board-none" data-test="board-clone">{{ boardCloneText(c, tongue) }}</p>
      <form class="form-stack" @submit.prevent="$emit('designate', c.repository)">
        <UFormField :label="t('board.repository.designate')" :help="t('board.repository.designateHelp')">
          <UInput :model-value="paths[c.repository] ?? ''" size="sm" class="field-wide" :placeholder="t('board.repository.pathPlaceholder')" data-test="board-clone-path" @update:model-value="(v) => type(c.repository, v)" />
        </UFormField>
        <div><UButton type="submit" size="sm" color="neutral" variant="outline" :label="t('board.repository.designateButton')" :loading="busy" data-test="board-clone-designate" /></div>
      </form>
    </div>
  </BaseFold>
</template>
