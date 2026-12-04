<script setup lang="ts">
// The listening line (card 320): Clair de lune on Spotify, in a new tab. Vue draws it in the failed cartouche, in the door's cartouche when the
// player has no room, and in the player's own until it is there. The same line, byte for byte, as the one utils/curtain.ts writes in the waiting
// cartouche (a string, drawn before Vue); a test holds the two together. No props: the line is one (a class given to it lands on the link).
const { t } = useI18n();
</script>

<template>
  <a class="curtain__listen" :href="CLAIR_DE_LUNE.track" target="_blank" rel="noopener noreferrer" data-test="curtain-listen">
    <svg class="curtain__note" viewBox="0 0 5 6" aria-hidden="true"><path :d="CLAIR_DE_LUNE.note" /></svg>
    <span>{{ t('shell.curtain.listen') }}</span><span class="curtain__hidden">{{ ` ${t('shell.curtain.listenWhere')}` }}</span>
  </a>
</template>
