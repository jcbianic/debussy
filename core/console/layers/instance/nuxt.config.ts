// L'instance dans la console : une couche Nuxt, comme une brique, sans en être une (ADR 0015). Sa page est l'orchestrateur, ses
// composants (components/instance/) des présentateurs, ses composables le relais de la passerelle (/instance), utils/instance.ts son
// modèle pur. Aucun CSS ici : l'aspect vit dans app/assets/css/ de la coque.
export default defineNuxtConfig({});
