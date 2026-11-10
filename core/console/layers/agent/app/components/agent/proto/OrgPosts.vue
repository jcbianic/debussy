<script setup lang="ts">
// PROTOTYPE, the view « Postes » : the organisation of the work, where the boxes are the posts and the faces the agents who hold them, with
// their weights. The Director, the Instance Master's post, then a column per board: its Board Master's post, and the posts under it.
// The hierarchy of posts (who watches over whom) is drawn by where they are declared; an agent may stand in several boxes.
import type { ProtoAgent } from "../../../utils/prototypeOrg";

const props = defineProps<{ agents: ProtoAgent[] }>();
const top = computed(() => PROTO_POSTS.find((p) => p.parent === null)!);
const masters = computed(() => PROTO_POSTS.filter((p) => p.parent === top.value.id));
const under = (id: string) => PROTO_POSTS.filter((p) => p.parent === id);
const board = (id: string | null) => PROTO_BOARDS.find((b) => b.id === id)?.label ?? "";
</script>

<template>
  <div class="org-a org-p">
    <p class="org-p__legend">
      <UIcon name="i-lucide-gauge" class="icon-s" />Seuil : {{ PROTO_THRESHOLD.instance }} % de la fenêtre de contexte<template v-for="(t, m) in PROTO_THRESHOLD.models" :key="m">, {{ m }} {{ t }} %</template>,
      un poste peut écrire le sien. Un master s'y relaie ; un orchestrateur y démarre une nouvelle session.
    </p>
    <div class="org-a__director"><UIcon name="i-lucide-user-round" class="icon-s" />Le Directeur</div>
    <div class="org-a__stem" />
    <AgentProtoPost :post="top" :agents="props.agents" class="org-p__top" />
    <div class="org-a__row">
      <section v-for="m in masters" :key="m.id" class="org-a__col">
        <span class="org-a__dept org-p__board"><UIcon name="i-lucide-kanban" class="icon-s" />board {{ board(m.board) }}</span>
        <AgentProtoPost :post="m" :agents="props.agents" />
        <ul v-if="under(m.id).length" class="org-a__team">
          <li v-for="p in under(m.id)" :key="p.id" class="org-a__member"><AgentProtoPost :post="p" :agents="props.agents" /></li>
        </ul>
      </section>
    </div>
  </div>
</template>
