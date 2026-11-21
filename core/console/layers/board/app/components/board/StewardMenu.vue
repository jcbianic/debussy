<script setup lang="ts">
// The menu ⋯ of a steward's panel, in its header: relieve (refused in words while the keeper works, the post is suspended or nobody is born yet),
// suspend or resume the post (resume says how many notices it holds), and ask the Board Steward for a change of rule. It asks nothing of the brick
// itself: it emits, and the panel opens the confirmation. Presenter: the page decides, the brick refuses.
import type { BoardKeeper, BoardStewardState } from "../../utils/boardStewards";

const props = defineProps<{ entry: BoardStewardState; keeper: BoardKeeper | undefined; refusal: string }>();
const emit = defineEmits<{ relieve: []; suspend: []; resume: []; ask: [] }>();
const off = computed(() => props.entry.status === "off");
const who = computed(() => (props.entry.kind === "task" && props.keeper ? ` ${props.keeper.name}` : ""));
const open = ref(false);
// An act closes the menu: its confirmation opens over the panel, and the menu left open would stay drawn above it.
const act = (what: "relieve" | "suspend" | "resume" | "ask") => { open.value = false; if (what === "relieve") emit("relieve"); else if (what === "suspend") emit("suspend"); else if (what === "resume") emit("resume"); else emit("ask"); };
const relieve = () => { if (!props.refusal) act("relieve"); };
</script>

<template>
  <UPopover v-model:open="open" :content="{ side: 'bottom', align: 'end' }">
    <UButton icon="i-lucide-ellipsis" color="neutral" variant="ghost" aria-label="Plus d'actions" data-test="steward-menu" />
    <template #content>
      <div class="steward-menu" role="menu" aria-label="Actions du steward" data-test="steward-menu-items">
        <button type="button" role="menuitem" class="steward-menu__item" :aria-disabled="refusal ? 'true' : undefined" data-test="steward-menu-relieve" @click="relieve">
          <UIcon name="i-lucide-repeat" class="icon-s" />
          <span><b>Relever{{ who }}…</b>
            <small v-if="refusal" class="steward-menu__refused" data-test="steward-menu-refusal">{{ refusal }}</small>
            <small v-else>Une session neuve du même agent ; un motif est demandé.</small></span>
        </button>
        <button v-if="off" type="button" role="menuitem" class="steward-menu__item" data-test="steward-menu-resume" @click="act('resume')">
          <UIcon name="i-lucide-play" class="icon-s" />
          <span><b>Reprendre…</b><small>{{ entry.held > 1 ? `${entry.held} avis retenus partiront` : `${entry.held} avis retenu partira` }} d'un coup</small></span>
        </button>
        <button v-else type="button" role="menuitem" class="steward-menu__item" data-test="steward-menu-suspend" @click="act('suspend')">
          <UIcon name="i-lucide-pause" class="icon-s" />
          <span><b>Suspendre…</b><small>Rien ne lui est dit ; les avis sont retenus.</small></span>
        </button>
        <hr>
        <button type="button" role="menuitem" class="steward-menu__item" data-test="steward-menu-ask" @click="act('ask')">
          <UIcon name="i-lucide-pen-line" class="icon-s" />
          <span><b>Demander un changement de règle</b><small>au Board Steward, qui écrit le fichier du board</small></span>
        </button>
      </div>
    </template>
  </UPopover>
</template>
