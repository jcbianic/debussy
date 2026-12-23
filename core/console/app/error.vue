<script setup lang="ts">
// An address no page has, or a page that failed: said in the console, its sidebar and its language, with ways out. Going elsewhere clears it (Nuxt's router).
import type { NuxtError } from "#app";

const props = defineProps<{ error: NuxtError }>();
const { t } = useI18n();
const route = useRoute();
const missing = computed(() => (props.error.status ?? props.error.statusCode) === 404);
const said = computed(() => (missing.value ? t("shell.error.notFound") : t("shell.error.failed")));
useHead({ title: said });
</script>

<template>
  <AppRoot>
    <NuxtLayout name="default">
      <AppPage>
        <template #title>{{ said }}</template>
        <div class="page-error" data-test="page-error">
          <p><code>{{ route.fullPath }}</code></p>
          <p>
            <NuxtLink to="/">{{ t("shell.home.title") }}</NuxtLink>
            <NuxtLink to="/agents">{{ t("agent.agents") }}</NuxtLink>
            <NuxtLink :to="OBSERVABILITY_NAV.to">{{ t("shell.observability.label") }}</NuxtLink>
          </p>
        </div>
      </AppPage>
    </NuxtLayout>
  </AppRoot>
</template>
