<script setup lang="ts">
// One setting of a section: its label, its value as the view says it (never a constant of the console), where it comes from (the file, this machine, the
// instance) and, for the file's, its line: its line as a short chip (a link into the editor while the editor shows this file, `linked`), or a discreet tag « défaut » whose title says what the default does
// when the file does not write it. A setting of this machine has no line: it leads to the board's page, where it is set. Presenter.
defineProps<{
  label: string;
  value?: string;
  source: "file" | "machine" | "instance";
  /** Its line in the file; 0: the file does not write it, the setting takes its default. */
  line?: number;
  linked?: boolean;
  /** What the default does, said when the file writes nothing of it. */
  fallback?: string;
  /** Where a setting of this machine is set. */
  to?: string;
  /** What is done there, said by the link (« se règle sur la page du board » when none). */
  action?: string;
  dataKey?: string;
}>();
defineEmits<{ reveal: [line: number] }>();
const { t } = useI18n();
</script>

<template>
  <div class="board-setting" :data-key="dataKey" :data-source="source" data-test="board-setting">
    <dt>{{ label }}</dt>
    <dd>
      <span class="board-setting__value"><slot>{{ value }}</slot></span>
      <template v-if="source === 'file'">
        <BoardSettingsLine v-if="line" :line="line" :linked="!!linked" @reveal="(l) => $emit('reveal', l)" />
        <span v-else class="board-tag" :title="fallback || t('board.settings.byDefault')" data-test="board-setting-default">{{ t("board.settings.defaultTag") }}</span>
      </template>
      <small v-else class="board-setting__source">
        <span data-test="board-setting-source">{{ source === "machine" ? t("board.settings.source.machine") : t("board.settings.source.instance") }}</span>
        <template v-if="source === 'machine' && to">{{ " · " }}<NuxtLink :to="to" class="board-link" data-test="board-setting-machine">{{ action ?? t("board.settings.setOnBoard") }}</NuxtLink></template>
      </small>
    </dd>
  </div>
</template>
