<script setup lang="ts">
import type { NuxtError } from "#app";
const props = defineProps<{ error: NuxtError }>();
useSkin();
const notFound = computed(() => props.error.statusCode === 404);
const title = computed(() => (notFound.value ? props.error.statusMessage || "Page introuvable" : "La console a rencontré une erreur"));
const text = computed(() => (notFound.value ? "Ce que tu cherches n'existe pas ou n'existe plus sur ce board." : props.error.message || "Une erreur inattendue s'est produite."));
useHead({ title: computed(() => `${title.value} · Debussy`) });
const back = () => clearError({ redirect: "/board/self" });
</script>

<template>
  <UApp>
    <main class="err" role="alert">
      <p class="code mono">{{ error.statusCode }}</p>
      <h1>{{ title }}</h1>
      <p class="text">{{ text }}</p>
      <div class="acts">
        <button type="button" class="back" autofocus @click="back"><UIcon name="i-lucide-arrow-left" class="size-4" />Retour au board</button>
        <a href="/" class="home">Accueil</a>
      </div>
    </main>
  </UApp>
</template>

<style scoped>
.err { min-height: 100dvh; display: flex; flex-direction: column; align-items: flex-start; justify-content: center; gap: 10px; max-width: 560px; margin: 0 auto; padding: 0 24px; background: var(--sk-ground); color: var(--sk-ink); }
.code { margin: 0; font-size: 13px; color: var(--sk-ink3); letter-spacing: .08em; }
h1 { margin: 0; font: var(--sk-title-weight) 28px/1.15 var(--sk-font-display); letter-spacing: var(--sk-title-tracking); }
.text { margin: 0; color: var(--sk-ink2); font-size: 14.5px; }
.acts { display: flex; align-items: center; gap: 16px; margin-top: 8px; }
.back { display: inline-flex; align-items: center; gap: 8px; min-height: 40px; padding: 0 18px; border: 1px solid var(--sk-ink); border-radius: var(--sk-radius); background: var(--sk-ink); color: var(--sk-ground); font: inherit; font-weight: 600; font-size: 14px; cursor: pointer; }
.back:focus-visible, .home:focus-visible { outline: 2px solid var(--sk-accent); outline-offset: 3px; }
.home { color: var(--sk-ink2); font-size: 14px; text-underline-offset: 3px; }
</style>
