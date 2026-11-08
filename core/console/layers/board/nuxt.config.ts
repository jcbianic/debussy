// La brique Board de la console : une couche Nuxt (enregistrée d'elle-même, comme tout dossier de layers/).
// Ses pages sont les orchestrateurs (un board, ses cartes : /boards/<id>, que son entrée dans la barre latérale ouvre ; la liste des
// boards et la configuration de chacun sont des pages de l'instance : /instance/boards, /instance/boards/<id>), ses composants (components/board/) des présentateurs, ses composables les modules profonds qui
// parlent à la passerelle, utils/boards.ts son modèle pur. Elle ne porte aucun CSS : l'aspect vit dans app/assets/css/ de la coque.
// Les cartes d'un board, elle les lit et les déplace par la passerelle (/cards?board=, /cards/{id}/state), sans rien importer de la couche
// Carte : c'est le board de la carte qui admet ou refuse un déplacement, côté domaine.
export default defineNuxtConfig({});
