<script setup lang="ts">
// A config drawn as its icons, or its text where it has none. Presenter.
defineProps<{ config: string }>();
const tongue = useTongue();
</script>

<template>
  <span class="card-contact__cfg" :title="cardConfigText(config, tongue)"><template v-for="(c, i) in cardConfigIcons(config)" :key="i"><UIcon v-if="'icon' in c" :name="c.icon" class="icon-s" /><span v-else class="card-config__text">{{ c.text }}</span></template></span>
</template>
