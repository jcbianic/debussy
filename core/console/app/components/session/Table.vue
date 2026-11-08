<script setup lang="ts">
// Les sessions en tableau : statut, nom, ID, owner, fil, dossier · modèle, coût, départ.
defineProps<{ sessions: SessionView[] }>();
</script>

<template>
  <div class="sess-table-wrap">
    <table class="sess-table" data-test="sessions">
      <thead>
        <tr><th>Statut</th><th>Nom</th><th>ID</th><th>Owner</th><th>Fil</th><th>Dossier · modèle</th><th class="sess-table__r">Coût</th><th>Démarrée</th></tr>
      </thead>
      <tbody>
        <tr v-for="s in sessions" :key="s.id" :data-closed="s.closed || undefined" data-test="session-row">
          <td><SessionStatus :status="s.status" :pending="s.pending" /></td>
          <td><SessionLink :session="s" /></td>
          <td><SessionId :id="s.id" /></td>
          <td>{{ s.owner }}</td>
          <td>{{ s.thread || "—" }}</td>
          <td class="sess-table__cwd"><span :title="s.cwd">{{ s.cwd || "—" }}</span><small>{{ modelLabel(s) }}</small></td>
          <td class="sess-table__r num">{{ usd(s.cost_usd) }}</td>
          <td class="num">{{ shortTime(s.started_at) }}</td>
        </tr>
      </tbody>
    </table>
  </div>
</template>
