<script setup lang="ts">
import { verdictKey } from "~/utils/home";

const { snapshot } = useCapabilities();
const name = computed(() => brandNameOf(snapshot.value));
useHead({ title: computed(() => `Accueil · ${name.value}`) });
const { waiting, fresh, elsewhere, hasSessions, waitingYou, sessions, health, groups, resume, lastDone, contextLabel, hasContexts, contextPaused, canRetry, showAll } = useHome();
</script>

<template>
  <div class="page">
    <p v-if="contextPaused" class="status" role="status"><UIcon name="i-lucide-octagon-pause" class="size-4" aria-hidden="true" />Les agents du contexte {{ contextLabel }} sont suspendus : aucune nouvelle session n'y démarre.</p>

    <header class="phead">
      <h1>Accueil</h1>
      <p class="pmeta">
        <span>{{ name }}</span>
        <span v-if="hasContexts">contexte {{ contextLabel }}</span>
        <span v-if="waitingYou">{{ waitingYou }} à toi</span>
        <button v-if="elsewhere.n" type="button" class="elsewhere" @click="showAll">{{ elsewhere.n }} en attente ailleurs ({{ elsewhere.labels.join(", ") }})</button>
      </p>
    </header>

    <div class="pup">
      <div class="left">
        <HomeHero v-if="waiting.featured" :item="waiting.featured" :is-new="fresh.has(verdictKey(waiting.featured))"><template #action><HomeGo :item="waiting.featured" /></template></HomeHero>
        <HomeCalm v-else-if="waiting.calm" :sessions="sessions" :last="lastDone" />

        <HomePanel v-if="waiting.verdicts.length" id="home-verdicts" title="À trancher" :n="`${waiting.verdicts.length} de plus`" plain>
          <ul class="rows" role="list"><HomeQueueRow v-for="i in waiting.verdicts" :key="i.key" :item="i" :can-retry="canRetry" :is-new="fresh.has(i.key)" /></ul>
        </HomePanel>
        <HomePanel v-if="waiting.director.length" id="home-director" title="T'attendent" :n="waiting.director.length" plain>
          <ul class="rows" role="list"><HomeQueueRow v-for="i in waiting.director" :key="i.key" :item="i" :can-retry="canRetry" :is-new="fresh.has(i.key)" /></ul>
        </HomePanel>
        <HomePanel v-if="waiting.blocked.length" id="home-blocked" title="Bloquées" :n="waiting.blocked.length" plain>
          <ul class="rows" role="list"><HomeQueueRow v-for="i in waiting.blocked" :key="i.key" :item="i" :can-retry="canRetry" :is-new="fresh.has(i.key)" /></ul>
        </HomePanel>
      </div>

      <aside class="rail" aria-label="Reprise et boucle">
        <HomeResume v-if="resume" :item="resume" />
        <HomePanel v-if="hasSessions && sessions.length && !waiting.calm" id="home-sessions" title="En cours" :n="sessions.length"><HomeSessions :items="sessions" /></HomePanel>
        <HomeHealth :health="health" :groups="groups" />
      </aside>
    </div>
  </div>
</template>

<style scoped>
.page { padding: 20px 28px 48px; display: flex; flex-direction: column; gap: 18px; }
.status { display: flex; align-items: center; gap: 8px; margin: 0; padding: 8px 14px; border: 1px solid var(--sk-warn); border-radius: var(--sk-radius); background: var(--sk-raised); color: var(--sk-ink); font-size: 13px; font-weight: 500; }
.phead { display: flex; flex-direction: column; gap: 4px; }
h1 { margin: 0; font: var(--sk-title-weight) 22px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.pmeta { display: flex; flex-wrap: wrap; align-items: baseline; gap: 2px 10px; margin: 0; font-size: 12px; color: var(--sk-ink2); }
.elsewhere { padding: 0; border: 0; background: none; font: inherit; font-weight: 600; color: var(--sk-accent); text-decoration: underline; text-underline-offset: 3px; text-align: left; cursor: pointer; }
.pup { display: grid; grid-template-columns: minmax(0, 2fr) minmax(0, 1fr); gap: 28px; align-items: start; }
.left { display: flex; flex-direction: column; gap: 22px; min-width: 0; }
.rail { display: flex; flex-direction: column; gap: 18px; min-width: 0; }
.rows { display: flex; flex-direction: column; gap: 6px; margin: 0; padding: 0; list-style: none; }
html[data-skin="partition"] .rows { gap: 0; }
@media (max-width: 1023px) { .pup { grid-template-columns: minmax(0, 1fr); } }
@media (max-width: 640px) { .page { padding: 16px 14px 32px; } }
</style>
