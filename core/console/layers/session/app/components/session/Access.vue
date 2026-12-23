<script setup lang="ts">
import type { AccessView } from "../../utils/sessions";

const props = defineProps<{ access: AccessView }>();
const { t } = useI18n();
// a mode the console has no words for reads as the harness says it
const mode = computed(() => (props.access.mode === "bypassPermissions" ? t("session.access.bypassPermissions") : props.access.mode));
const tags = computed(() => props.access.tools.map((t) => ({ label: t.name, count: t.uses, icon: toolIcon(t.name) })));
</script>

<template>
  <div class="sess-access" data-test="access">
    <p v-if="access.mode" class="sess-access__mode"><UIcon name="i-lucide-shield-check" class="icon-m" /><b :title="access.mode">{{ mode }}</b></p>
    <BaseTags :tags="tags" />
  </div>
</template>
