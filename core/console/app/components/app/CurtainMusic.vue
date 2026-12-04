<script setup lang="ts">
// The door's music (card 320): Spotify's player in a cartouche of its own, beside the door or above the moon (assets/css/components/curtain.css, by
// WIDE). Until the embed announces itself with a message from its own window, at Spotify's origin (the content is never read), the cartouche holds the
// listening line and the iframe waits unseen: offline, the line is all there is. The iframe is drawn at the mount, once the listener is set, never by the server: its first message cannot leave before we listen.
// The curtain mounts it in `up` alone, so each return of the door starts again, and `down` and `failed` call Spotify not at all. No props.
const { t } = useI18n();
const ready = ref(false);
const drawn = ref(false);
const player = useTemplateRef<HTMLIFrameElement>("player");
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
