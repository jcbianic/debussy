<script setup lang="ts">
// An avatar changed in its source: the instance's image and the source's side by side, then the Director's choice, replace or keep,
// emitted as is (nothing changes before). `version` is the source's short id of the moment: the images' addresses carry it, to be read
// again at the next change; `busy` while a choice goes (its failure is the page's). The gateway serves both images (GET /avatars/{name}[/upstream]).
const props = defineProps<{ name: string; version: string; busy: boolean }>();
const emit = defineEmits<{ replace: []; keep: [] }>();
const { t } = useI18n();
const here = computed(() => `/api/avatars/${encodeURIComponent(props.name)}`);
</script>

<template>
  <div class="avatar-change" data-test="avatar-change">
    <figure class="avatar-change__one">
      <img :src="`${here}?v=${version}`" :alt="t('agent.avatarChange.current')" data-test="avatar-current">
      <figcaption>{{ t("agent.avatarChange.current") }}</figcaption>
    </figure>
    <figure class="avatar-change__one">
      <img :src="`${here}/upstream?v=${version}`" :alt="t('agent.avatarChange.upstream')" data-test="avatar-upstream">
      <figcaption>{{ t("agent.avatarChange.upstream") }}</figcaption>
    </figure>
    <div class="avatar-change__acts">
      <UButton size="sm" color="primary" icon="i-lucide-replace" :label="t('agent.avatarChange.replace')" :disabled="busy" data-test="avatar-replace" @click="emit('replace')" />
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-check" :label="t('agent.avatarChange.keep')" :disabled="busy" data-test="avatar-keep" @click="emit('keep')" />
    </div>
  </div>
</template>
