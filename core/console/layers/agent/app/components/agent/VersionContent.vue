<script setup lang="ts">
// What a version is made of, read from the agent its missions kept (nothing stored): its instructions, its permissions (skills, the tools
// it may use, those it never may), then what changed since the version before it: the instructions line by line, the permissions gained
// and lost. The first version has none before it. Props in, nothing out.
import type { AgentVersion } from "../../utils/assignments";

const props = defineProps<{ version: AgentVersion; before?: AgentVersion }>();
const { t } = useI18n();
const lines = computed(() => (props.before ? lineDiff(props.before.instructions, props.version.instructions) : []));
const same = computed(() => lines.value.every((l) => l.kind === "same"));
const sets = computed(() => [
  { id: "skills", label: t("agent.version.skills"), now: props.version.skills, was: props.before?.skills },
  { id: "allowed", label: t("agent.version.allowed"), now: props.version.allowed_tools, was: props.before?.allowed_tools },
  { id: "disallowed", label: t("agent.version.disallowed"), now: props.version.disallowed_tools, was: props.before?.disallowed_tools },
]);
const moved = computed(() => sets.value.map((s) => ({ ...s, ...listChange(s.was, s.now) })).filter((s) => s.added.length || s.removed.length));
</script>

<template>
  <div class="version-content">
    <BaseMarkdown v-if="version.instructions" :text="version.instructions" data-test="version-instructions" />
    <BaseEmpty v-else data-test="version-instructions">{{ $t('agent.page.noInstructions') }}</BaseEmpty>
    <dl class="version-content__perms" data-test="version-permissions">
      <template v-for="s in sets" :key="s.id">
        <dt>{{ s.label }}</dt>
        <dd>{{ s.now?.length ? s.now.join(", ") : s.id === "skills" || s.id === "disallowed" ? $t('agent.version.none') : $t('agent.version.all') }}</dd>
      </template>
    </dl>
    <h4 class="version-content__title">{{ $t('agent.version.changes') }}</h4>
    <div data-test="version-changes">
      <p v-if="!before" class="agent-title">{{ $t('agent.version.first') }}</p>
      <template v-else>
        <p v-if="same && !moved.length" class="agent-title">{{ $t('agent.version.unchanged') }}</p>
        <pre v-if="!same" class="version-content__diff" data-test="version-diff"><span v-for="(l, i) in lines" :key="i" :data-kind="l.kind">{{ l.text }}</span></pre>
        <ul v-if="moved.length" class="version-content__moves">
          <li v-for="s in moved" :key="s.id">
            <b>{{ s.label }}</b>
            <span v-for="n in s.added" :key="`+${n}`" data-kind="add" class="mono">+ {{ n }}</span>
            <span v-for="n in s.removed" :key="`-${n}`" data-kind="del" class="mono">− {{ n }}</span>
          </li>
        </ul>
      </template>
    </div>
  </div>
</template>
