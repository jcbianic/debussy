<script setup lang="ts">
// « Ça tourne ? »: one light for the whole instance, the worst level of its parts (sessions, machine, quota, line of commands) as the
// Home takes it, and each part as a link to the tab of Observabilité that watches it. A reading that failed makes the light « unknown »,
// never green. Presenter: it computes nothing, the Home hands it the verdict.
import type { HomeHealth } from "~/utils/home";

defineProps<{ health: HomeHealth }>();
</script>

<template>
  <section class="home-health" :data-level="health.level" :aria-label="$t('shell.home.health')" data-test="home-health">
    <p class="home-health__said" role="status"><span class="home-health__dot" aria-hidden="true" /><b data-test="home-health-said">{{ health.headline }}</b></p>
    <ul class="home-health__parts">
      <li v-for="p in health.parts" :key="p.id">
        <NuxtLink :to="p.to" class="home-health__part" :data-level="p.level" :data-test="`home-health-${p.id}`">
          <span class="home-health__label">{{ p.label }}</span><span class="home-health__value">{{ p.said }}</span>
        </NuxtLink>
      </li>
    </ul>
  </section>
</template>
