<script setup lang="ts">
// Dit quelle release sert cette page. L'état vient du plugin `new-version`, qui interroge le proxy du superviseur (/__bg/state) ;
// en dev, il n'y en a pas : on l'affiche alors comme « dev ».
const { public: pub } = useRuntimeConfig();
const stale = useState("stale-build", () => false);
const reload = () => window.location.reload();
</script>

<template>
  <div class="ver" :data-state="stale ? 'stale' : 'ok'">
    <p class="num"><span class="mono">{{ pub.buildId }}</span><span v-if="!stale"> · actif</span></p>
    <button v-if="stale" type="button" @click="reload">Nouvelle version prête : recharger</button>
  </div>
</template>

<style scoped>
.ver { font: 11px/1.5 var(--sk-font-mono); color: var(--sk-rail-ink2); }
.ver p { margin: 0; overflow: hidden; text-overflow: ellipsis; white-space: nowrap; }
.ver button { margin-top: 2px; padding: 0; border: 0; background: none; color: var(--sk-rail-ink); font: inherit; font-weight: 600; text-decoration: underline; cursor: pointer; }
</style>
