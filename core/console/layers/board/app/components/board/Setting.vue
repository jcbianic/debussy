<script setup lang="ts">
// One setting of a section: its label, its value as the view says it (never a constant of the console), where it comes from (the file, this machine, the
// instance) and, for the file's, its line: a link into the editor while the editor shows this file (`linked`), or « par défaut » with what the default does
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
      <small class="board-setting__source">
        <span data-test="board-setting-source">{{ source === "file" ? t("board.settings.source.file") : source === "machine" ? t("board.settings.source.machine") : t("board.settings.source.instance") }}</span>
        <template v-if="source === 'file'">
          <template v-if="line">
            {{ " · " }}<button v-if="linked" type="button" class="board-link num" data-test="board-setting-reveal" @click="$emit('reveal', line!)">{{ t("board.settings.line", { line }) }}</button>
            <span v-else class="num">{{ t("board.settings.line", { line }) }}</span>
          </template>
          <template v-else>{{ " · " }}{{ t("board.settings.byDefault") }}<template v-if="fallback"> : {{ fallback }}</template></template>
        </template>
        <template v-else-if="source === 'machine' && to">
          {{ " · " }}<NuxtLink :to="to" class="board-link" data-test="board-setting-machine">{{ action ?? t("board.settings.setOnBoard") }}</NuxtLink>
        </template>
      </small>
    </dd>
  </div>
</template>
