<script setup lang="ts">
withDefaults(defineProps<{ icon: string; tint?: string; size?: "s" | "l" }>(), { tint: "", size: "s" });
</script>

<template>
  <span class="mark" :data-tint="tint || undefined" :data-size="size" aria-hidden="true"><UIcon :name="icon" class="mark__icon" /></span>
</template>
