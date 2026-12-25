<script setup lang="ts">
import type { Owners } from "../../../../../app/utils/owner";
import type { BoardAuthorShown, BoardVersionView } from "../../utils/boardVersions";

const props = defineProps<{ version: BoardVersionView; owners: Owners; authored: boolean }>();
const { shortTime, dayTime } = useFormat();
const tongue = useTongue();
const { t } = useI18n();
const open = ref(false);
const authors = computed(() => props.version.authors.map((a) => boardVersionAuthor(a, props.owners, tongue.value)));
const card = (a: BoardAuthorShown) => (a.card ? t("board.versions.card", { n: a.card.n }) : "");
const names = computed(() => authors.value.map((a) => [a.name, card(a)].filter(Boolean).join(", ")).join(" ; "));
const nobody = computed(() => authors.value.every((a) => a.unknown));   // greyed: no author recorded, or none known here
</script>

<template>
  <li data-test="board-version">
    <BaseDisclosure v-model:open="open" dense>
      <template #label>
        <span class="board-version__at num" :title="dayTime(version.at)">{{ shortTime(version.at) }}</span>
        <span v-if="authored" class="board-version__who" :data-none="nobody || undefined" :title="names || undefined">
          <template v-if="authors.length">
            <span class="board-version__faces">
              <template v-for="(a, i) in authors" :key="i">
                <UIcon v-if="a.unknown" name="i-lucide-user-round-x" class="icon-m" />
                <BasePersonaFace v-else :persona="a.persona" :voice="a.persona ? undefined : { name: a.name, face: null }" size="s" />
              </template>
            </span>
            <span class="board-version__name">
              <template v-for="(a, i) in authors" :key="i">{{ i ? ", " : "" }}{{ a.name }}<span v-if="a.card && authors.length === 1" class="board-version__card num"> · {{ card(a) }}</span></template>
            </span>
          </template>
          <template v-else><UIcon name="i-lucide-circle-dashed" class="icon-m" /><span class="board-version__name">{{ $t('board.versions.noAuthor') }}</span></template>
        </span>
        <span class="board-version__said">
          <span class="board-version__text">{{ version.subject }}</span>
          <BasePill v-if="version.created" outline data-test="board-version-created">{{ $t('board.versions.created') }}</BasePill>
        </span>
        <span class="board-version__delta num">
          <span :data-kind="version.added ? 'add' : undefined" :data-zero="version.added ? undefined : ''">+{{ version.added }}</span>
          <span :data-kind="version.removed ? 'del' : undefined" :data-zero="version.removed ? undefined : ''">−{{ version.removed }}</span>
        </span>
      </template>
      <p class="board-version__facts">
        <span v-for="(a, i) in authors" :key="i" class="board-version__author">
          <UIcon v-if="a.unknown" name="i-lucide-user-round-x" class="icon-m" />
          <BasePersonaFace v-else :persona="a.persona" :voice="a.persona ? undefined : { name: a.name, face: null }" size="s" />
          <span>{{ a.name }}<template v-if="a.card"> · <NuxtLink v-if="a.card.to" :to="a.card.to" :title="a.card.title">{{ card(a) }}</NuxtLink><template v-else>{{ card(a) }}</template></template></span>
        </span>
        <span v-if="!authors.length"><UIcon name="i-lucide-circle-dashed" class="icon-m" />{{ $t('board.versions.noAuthor') }}</span>
        <span :title="$t('board.versions.commit')"><UIcon name="i-lucide-git-commit-horizontal" class="icon-m" /><span class="mono">{{ version.commit }}</span></span>
      </p>
      <div v-if="version.body" class="board-version__why"><BaseMarkdown :text="version.body" /></div>
      <BaseClamp v-if="version.lines.length"><BaseDiff :lines="version.lines" class="board-version__diff" /></BaseClamp>
    </BaseDisclosure>
  </li>
</template>
