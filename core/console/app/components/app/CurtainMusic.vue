<script setup lang="ts">
const { t } = useI18n();
const ready = ref(false);
const drawn = ref(false);
const player = useTemplateRef<HTMLIFrameElement>("player");
// The iframe is drawn at the mount, once the listener is set, never by the server: its first message cannot leave before we listen. Until it comes (from Spotify's origin), the listening line is shown.
const hear = (e: MessageEvent) => {
  const embed = player.value?.contentWindow;
  if (e.origin !== CLAIR_DE_LUNE.origin || !embed || e.source !== embed) return;
  ready.value = true;
  window.removeEventListener("message", hear);
};
onMounted(() => { window.addEventListener("message", hear); drawn.value = true; });
onBeforeUnmount(() => window.removeEventListener("message", hear));
</script>

<template>
  <div class="curtain__cartouche curtain-music" data-test="curtain-music" :data-ready="ready ? '' : undefined">
    <AppCurtainListen />
    <iframe
      v-if="drawn" ref="player" class="curtain-music__player" :src="CLAIR_DE_LUNE.embed" width="100%" height="80" allow="encrypted-media"
      referrerpolicy="no-referrer" :title="t('shell.curtain.player')"
    />
  </div>
</template>
