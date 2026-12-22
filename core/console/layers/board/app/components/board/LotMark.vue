<script setup lang="ts">
defineProps<{ lot: string; landed?: boolean }>();
defineEmits<{ filter: [lot: string] }>();
const { t } = useI18n();
</script>

<template>
  <button type="button" class="lotpip" :data-landed="landed || undefined" :title="landed ? t('board.lots.pipLanded', { name: lot }) : t('board.lots.pip', { name: lot })" data-test="card-lot-mark" @click="$emit('filter', lot)">
    <UIcon name="i-lucide-package" class="icon-s" />{{ lot }}
  </button>
</template>
