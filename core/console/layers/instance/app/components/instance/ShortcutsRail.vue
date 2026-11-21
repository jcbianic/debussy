<script setup lang="ts">
// The Raccourcis page's rail: ask a session of the instance to edit them (it is told their grammar and every command of the console with
// its keys, then what the Director writes; its page opens), and how a shortcut is written, to write one by hand.
defineProps<{ busy: boolean; failure: string }>();
const draft = defineModel<string>({ required: true });
const files = defineModel<File[]>("files", { required: true });
defineEmits<{ ask: [] }>();
</script>

<template>
  <BaseFold title="Demander à l'instance" icon="i-lucide-bot">
    <p class="instance-panel__text">
      Une session de l'instance édite <code>debussy.toml</code> pour vous : elle reçoit la grammaire, toutes les commandes de la console et
      leurs touches, puis ce que vous écrivez ici. Vous la suivez sur sa page.
    </p>
    <BaseComposer v-model="draft" v-model:files="files" surface="instance-steward" :busy="busy" :failure="failure" icon="i-lucide-message-square-plus" label="Ouvrir la session"
                  placeholder="Par exemple : g p pour le board produit, aucun raccourci pour le compte…"
                  aria-label="Ce que la session de l'instance doit changer aux raccourcis" optional data-test="shortcuts-ask" @submit="$emit('ask')" />
  </BaseFold>
  <BaseFold title="Écrire un raccourci" icon="i-lucide-keyboard">
    <dl class="facts" data-test="shortcuts-grammar">
      <dt>Une touche</dt><dd class="mono">? · / · u · escape · f5</dd>
      <dt>Un accord</dt><dd class="mono">meta+k · ctrl+alt+b · shift+a</dd>
      <dt>Deux touches</dt><dd class="mono">g s</dd>
      <dt>Plusieurs</dt><dd class="mono">meta+k, ?</dd>
      <dt>Aucun</dt><dd class="mono">aucun</dd>
      <dt>Par défaut</dt><dd>le champ vide</dd>
    </dl>
    <p class="instance-panel__text">
      <code>meta</code> est ⌘ sur macOS, Ctrl ailleurs. Avec <code>alt</code> : une lettre, un chiffre, une touche F ou une flèche. Une touche
      ne va qu'à une commande : celle que l'instance donne est retirée aux autres. Évitez les chiffres et les crochets seuls, qui demandent Maj
      ou AltGr sur un clavier AZERTY.
    </p>
  </BaseFold>
</template>
