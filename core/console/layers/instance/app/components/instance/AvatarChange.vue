<script setup lang="ts">
// An avatar changed in its library: the instance's image and the library's side by side, then the Director's choice, replace or keep,
// emitted as is (nothing changes before). `stamp` changes with each choice, in the images' addresses, for them to be read again;
// `busy` while a choice goes, `failure` says why one failed. The gateway serves both images (GET /avatars/{name}[/upstream]).
const props = defineProps<{ name: string; stamp: number; busy: boolean; failure: string }>();
const emit = defineEmits<{ replace: []; keep: [] }>();
const { t } = useI18n();
const here = computed(() => `/api/avatars/${encodeURIComponent(props.name)}`);
</script>

<template>
  <div class="avatar-change" data-test="avatar-change">
    <figure class="avatar-change__one">
      <img :src="`${here}?v=${stamp}`" :alt="t('instance.avatar.current')" data-test="avatar-current">
      <figcaption>{{ t("instance.avatar.current") }}</figcaption>
    </figure>
    <figure class="avatar-change__one">
      <img :src="`${here}/upstream?v=${stamp}`" :alt="t('instance.avatar.upstream')" data-test="avatar-upstream">
      <figcaption>{{ t("instance.avatar.upstream") }}</figcaption>
    </figure>
    <div class="avatar-change__acts">
      <UButton size="sm" color="primary" icon="i-lucide-replace" :label="t('instance.avatar.replace')" :disabled="busy" data-test="avatar-replace" @click="emit('replace')" />
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-check" :label="t('instance.avatar.keep')" :disabled="busy" data-test="avatar-keep" @click="emit('keep')" />
    </div>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="avatar-failure">{{ failure }}</BaseNotice>
  </div>
</template>
