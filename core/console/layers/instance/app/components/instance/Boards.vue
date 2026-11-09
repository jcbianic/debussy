<script setup lang="ts">
// The instance's boards, one of its pages: there one asks for a board (a session writes its file, boards/<id>.toml), sees those being
// created and the files that are none. A board defined has its own page and its entry in the sidebar.
</script>

<template>
  <section class="instance-panel instance-panel--wide" data-test="instance-boards">
    <header class="instance-panel__head"><h2>Boards</h2></header>
    <p class="instance-panel__text">
      Ce qui donne leur sens aux états des cartes, un fichier par board dans le dépôt de l'instance (<code>boards/&lt;id&gt;.toml</code>).
      Chaque board défini a son entrée dans la barre latérale.
    </p>
    <div class="instance-panel__acts"><UButton to="/instance/boards" icon="i-lucide-kanban" color="neutral" variant="outline" label="Les boards de l'instance" data-test="instance-boards-link" /></div>
  </section>
</template>
