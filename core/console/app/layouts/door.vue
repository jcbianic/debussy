<script setup lang="ts">
// The door's layout (pages/login.vue): nothing around the page, which draws its own scene. It exists so that the door is drawn inside a layout
// transition (`app.layoutTransition`, nuxt.config.ts): Vue reads a branch's way out from the way it came in, and a transition needs one element,
// not a bare slot, so the door can fade away over the console only if it too is a layout, with a root.
</script>

<template>
  <div><slot /></div>
</template>
