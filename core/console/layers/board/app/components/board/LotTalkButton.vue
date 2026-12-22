<script setup lang="ts">
// The button of a lot's conversation on the board (card 637), in a lane's head and beside a chip of the strip. Its id is where the panel gives the focus back.
defineProps<{ lot: string; open: boolean }>();
defineEmits<{ talk: [lot: string] }>();
const { t } = useI18n();
</script>

<template>
  <BaseTalkButton :id="boardLotTalkId(lot)" class="lot-say" :name="lot" :title="t('board.lotTalk.button', { name: lot })" :aria-label="t('board.lotTalk.button', { name: lot })" :aria-expanded="open" @talk="$emit('talk', lot)" />
</template>
