<script setup lang="ts">
// « voir le brouillon », beside a text that says something was written there; nothing when no gesture waits (an instance written in place has no draft)
const { t } = useI18n();
const { waiting, show } = useDraftLink();
</script>

<template>
  <button v-if="waiting" type="button" class="link-button" data-test="draft-link" @click="show">{{ t("shell.draftLink") }}</button>
</template>
