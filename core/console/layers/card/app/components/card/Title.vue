<script setup lang="ts">
// A card's title and its renaming (`BaseRename`). Presenter: the page does the renaming.
const { t } = useI18n();
defineProps<{ title: string; editable: boolean; busy: boolean; failure: string; provisional?: boolean }>();
const emit = defineEmits<{ rename: [title: string] }>();
</script>

<template>
  <BaseRename
    class="card-title" :data-provisional="provisional || undefined" :value="title" :editable="editable" :busy="busy" :failure="failure" :maxlength="120" data-test="card-title"
    :words="{ rename: t('card.rename.rename'), field: t('card.rename.field'), save: t('card.rename.save'), cancel: t('card.cancel') }"
    @rename="(to: string) => emit('rename', to)"
  >
    <span class="card-title__text" :title="title" data-test="card-title">{{ title }}</span>
  </BaseRename>
</template>
