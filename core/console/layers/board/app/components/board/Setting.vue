<script setup lang="ts">
// the value as the view says it, never a constant of the console
defineProps<{
  label: string;
  value?: string;
  source: "file" | "machine" | "instance";
  line?: number;
  linked?: boolean;
  fallback?: string;
  to?: string;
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
