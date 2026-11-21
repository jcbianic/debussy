<script setup lang="ts">
// The Director's image, as a panel of the Instance page: how they are shown (their image, else their initial, and their name), a
// picked image emitted as `send`, `remove` to take it away. `sending` and `removing` while an act goes; `failure` says why one failed.
import type { DirectorPersona } from "../../utils/instance";

const props = defineProps<{ persona: DirectorPersona; stamp: number; sending: boolean; removing: boolean; failure: string }>();
const emit = defineEmits<{ send: [image: File]; remove: [] }>();
const picker = useTemplateRef<HTMLInputElement>("picker");
function picked() {
  const image = picker.value?.files?.[0];
  if (image) emit("send", image);
  if (picker.value) picker.value.value = "";   // the same image may be picked again
}
const { t } = useI18n();
const src = computed(() => (props.persona.has_avatar ? `/api/director/avatar?v=${props.stamp}` : null));
</script>

<template>
  <section class="instance-panel" data-test="director-avatar">
    <header class="instance-panel__head"><h2>{{ t("instance.director.title") }}</h2></header>
    <div class="instance-acts">
      <InstanceLogo :src="src" :initial="persona.name.slice(0, 1).toUpperCase()" />
      <span data-test="director-name">{{ persona.name }}</span>
    </div>
    <p class="instance-panel__hint">{{ t("instance.director.hint") }}</p>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert">{{ failure }}</BaseNotice>
    <div class="instance-panel__acts">
      <input ref="picker" type="file" accept="image/png,image/jpeg,image/webp" hidden data-test="director-avatar-file" @change="picked">
      <UButton size="sm" color="neutral" variant="outline" icon="i-lucide-image-up" :label="t('instance.director.change')" :loading="sending"
               data-test="director-avatar-change" @click="picker?.click()" />
      <UButton v-if="persona.has_avatar" size="sm" color="neutral" variant="ghost" icon="i-lucide-trash-2" :label="t('instance.director.remove')" :loading="removing"
               data-test="director-avatar-remove" @click="emit('remove')" />
    </div>
  </section>
</template>
