<script setup lang="ts">
// The key of the workflow's marks, under the drawing: the Director's verdict and the one it only asks again, a post and a recruit, then what a gate takes (a piece, what the Director may
// demand, the sub-cards). Said to no screen reader: each box says it itself. Presenter.
import type { Voice } from "~/utils/persona";

defineProps<{ director: Voice }>();
const { t } = useI18n();
</script>

<template>
  <div class="board-flow-key" aria-hidden="true" data-test="board-flow-legend">
    <span><span class="dir"><BasePersonaFace :voice="director" size="m" /><span class="dir__g"><UIcon name="i-lucide-gavel" /></span></span>{{ t("board.flow.legend.verdict") }}</span>
    <span><span class="dir" data-same><BasePersonaFace :voice="director" size="m" /><span class="dir__g"><UIcon name="i-lucide-gavel" /></span></span>{{ t("board.flow.legend.same") }}</span>
    <span><span class="ring" /><UIcon name="i-lucide-flag" class="icon-s" />{{ t("board.flow.legend.post") }}</span>
    <span><span class="ring" data-kind="recruit" />{{ t("board.flow.legend.recruit") }}</span>
    <span class="board-flow-key__sep" />
    <span>{{ t("board.flow.legend.enter") }}</span>
    <span><span class="gdisc" data-k="artifact"><UIcon name="i-lucide-file" /></span><span class="gdisc" data-k="artifact"><UIcon name="i-lucide-link" /></span>{{ t("board.flow.legend.piece") }}</span>
    <span><span class="gdisc" data-k="demand"><UIcon name="i-lucide-images" /></span>{{ t("board.flow.legend.demand") }}</span>
    <span><span class="gdisc" data-k="children"><UIcon name="i-lucide-layers" /></span>{{ t("board.flow.legend.children") }}</span>
  </div>
</template>
