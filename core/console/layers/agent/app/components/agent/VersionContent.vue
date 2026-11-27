<script setup lang="ts">
// What a version is made of, read from the agent its missions kept (nothing stored): its instructions (held to a few lines, unfolded on
// demand) over its permissions (skills, the tools it may use, those it never may), each a chip; then what changed since the version before
// it: the instructions line by line, a line removed before the one that replaces it, and the permissions gained and lost, the count of each
// in the head of its section. The first version has none before it. Props in, nothing out.
import type { AgentVersion } from "../../utils/assignments";

const props = defineProps<{ version: AgentVersion; before?: AgentVersion }>();
const { t } = useI18n();
const MARK = { same: "  ", del: "- ", add: "+ " } as const;
const lines = computed(() => (props.before ? lineDiff(props.before.instructions, props.version.instructions) : []));
const marked = computed(() => lines.value.map((l) => MARK[l.kind] + l.text));
const same = computed(() => lines.value.every((l) => l.kind === "same"));
const sets = computed(() => [
  { id: "skills", label: t("agent.version.skills"), now: props.version.skills, was: props.before?.skills, none: t("agent.version.none") },
  { id: "allowed", label: t("agent.version.allowed"), now: props.version.allowed_tools, was: props.before?.allowed_tools, none: t("agent.version.all") },
  { id: "disallowed", label: t("agent.version.disallowed"), now: props.version.disallowed_tools, was: props.before?.disallowed_tools, none: t("agent.version.none") },
]);
const moved = computed(() => sets.value.map((s) => ({ ...s, ...listChange(s.was, s.now) })).filter((s) => s.added.length || s.removed.length));
const added = computed(() => lines.value.filter((l) => l.kind === "add").length + moved.value.reduce((n, s) => n + s.added.length, 0));
const removed = computed(() => lines.value.filter((l) => l.kind === "del").length + moved.value.reduce((n, s) => n + s.removed.length, 0));
</script>

<template>
  <BaseFold name="version-made" :title="$t('agent.version.made')" icon="i-lucide-scroll-text">
    <div class="version-content">
      <BaseClamp v-if="version.instructions"><BaseMarkdown :text="version.instructions" class="agent-instructions" data-test="version-instructions" /></BaseClamp>
      <BaseEmpty v-else data-test="version-instructions">{{ $t('agent.page.noInstructions') }}</BaseEmpty>
      <dl class="version-content__perms" data-test="version-permissions">
        <div v-for="s in sets" :key="s.id">
          <dt>{{ s.label }}</dt>
          <dd><template v-if="s.now?.length"><BasePill v-for="n in s.now" :key="n">{{ n }}</BasePill></template><span v-else class="agent-none">{{ s.none }}</span></dd>
        </div>
      </dl>
    </div>
  </BaseFold>
  <BaseFold name="version-changes" :title="before ? $t('agent.version.changes', { n: before.number }) : $t('agent.version.changesFirst')" icon="i-lucide-git-compare">
    <template v-if="added || removed" #meta>
      <span class="version-content__delta" :title="$t('agent.version.delta', { added, removed })"><b data-kind="add">+{{ added }}</b><b data-kind="del">−{{ removed }}</b></span>
    </template>
    <p v-if="!before" class="agent-title">{{ $t('agent.version.first') }}</p>
    <p v-else-if="same && !moved.length" class="agent-title">{{ $t('agent.version.unchanged') }}</p>
    <template v-else>
      <BaseDiff v-if="!same" :lines="marked" class="version-content__diff" data-test="version-diff" />
      <dl v-if="moved.length" class="version-content__moves">
        <template v-for="s in moved" :key="s.id">
          <dt>{{ s.label }}</dt>
          <dd>
            <BasePill v-for="n in s.removed" :key="`-${n}`" tone="bad" outline>− {{ n }}</BasePill>
            <BasePill v-for="n in s.added" :key="`+${n}`" tone="ok" outline>+ {{ n }}</BasePill>
          </dd>
        </template>
      </dl>
    </template>
  </BaseFold>
</template>
