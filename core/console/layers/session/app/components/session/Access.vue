<script setup lang="ts">
// A session's permissions: the mode Claude Code announced and the tools it used, with their number of uses.
import type { AccessView } from "../../utils/sessions";

const props = defineProps<{ access: AccessView }>();
const tags = computed(() => props.access.tools.map((t) => ({ label: t.name, count: t.uses, icon: toolIcon(t.name) })));
</script>

<template>
  <div class="sess-access" data-test="access">
    <p v-if="access.mode" class="sess-access__mode"><UIcon name="i-lucide-shield-check" class="icon-m" /><b class="mono">{{ access.mode }}</b></p>
    <BaseTags :tags="tags" />
  </div>
</template>
