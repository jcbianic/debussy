<script setup lang="ts">
// Les boards de l'instance, une de ses pages : on y en demande un (une session écrit son fichier, boards/<id>.toml), on y voit ceux en
// création et les fichiers qui n'en sont pas. Un board défini a sa page et son entrée dans la barre latérale. Présentateur.
</script>

<template>
  <section class="instance-section" data-test="instance-boards">
    <h2>Boards</h2>
    <p class="instance-hint">
      Ce qui donne leur sens aux états des cartes, un fichier par board dans le dépôt de l'instance (<code>boards/&lt;id&gt;.toml</code>).
      Chaque board défini a son entrée dans la barre latérale.
    </p>
    <div><UButton to="/instance/boards" icon="i-lucide-kanban" color="neutral" variant="outline" label="Les boards de l'instance" data-test="instance-boards-link" /></div>
  </section>
</template>
