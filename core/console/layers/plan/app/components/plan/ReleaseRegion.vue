<script setup lang="ts">
// The region of the releases: those still to deliver, in order, each with its state, and the form that makes one (a name, an indicative date).
// A ready release is delivered here, by the Director alone (the plan refuses anyone else). It acts through usePlanRelease and binds no key.
const { t } = useI18n();
const props = withDefaults(defineProps<{ boards?: string[] }>(), { boards: () => [] });
const view = usePlanRelease(() => props.boards);
const { releases, viewer, busy, failure } = view;
const name = ref("");
const date = ref("");
const add = async () => {
  if (!name.value.trim() || busy.value) return;
  if (await view.create(name.value.trim(), date.value)) { name.value = ""; date.value = ""; }
};
</script>

<template>
  <section class="plan-releases" data-test="plan-releases" :aria-busy="busy">
    <h3 class="plan-list__group">{{ t("plan.release.title") }}<span>{{ releases.length }}</span></h3>
    <p class="plan-road__hint">{{ t("plan.release.hint") }}</p>
    <p v-if="!releases.length" class="plan-road__hint" data-test="plan-release-none">{{ t("plan.release.none") }}</p>
    <div class="plan-releases__list">
      <PlanRelease v-for="r in releases" :key="r.key" :release="r" :viewer="viewer" :busy="busy" @deliver="view.deliver" />
    </div>
    <form class="plan-releases__add" @submit.prevent="add">
      <UInput v-model="name" :aria-label="t('plan.release.name')" :placeholder="t('plan.release.namePlaceholder')" data-test="plan-release-name" />
      <UInput v-model="date" type="date" :aria-label="t('plan.release.date')" data-test="plan-release-date" />
      <UButton type="submit" size="sm" icon="i-lucide-plus" :label="t('plan.release.add')" :disabled="busy || !name.trim()" data-test="plan-release-add" />
    </form>
    <BaseNotice v-if="failure" tone="bad" icon="i-lucide-circle-alert" data-test="plan-failure">{{ failure }}</BaseNotice>
  </section>
</template>
