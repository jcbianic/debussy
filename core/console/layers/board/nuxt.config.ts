// La brique Board de la console : une couche Nuxt (enregistrée d'elle-même, comme tout dossier de layers/).
// Ses pages sont les orchestrateurs (la liste des boards est une page de l'instance, /instance/boards ; chaque board a la sienne,
// /boards/<id>, et son entrée dans la barre latérale), ses composants (components/board/) des présentateurs, ses composables les modules profonds qui
// parlent à la passerelle, utils/boards.ts son modèle pur. Elle ne porte aucun CSS : l'aspect vit dans app/assets/css/ de la coque.
// Les cartes d'un board, elle les lit et les déplace par la passerelle (/cards?board=, /cards/{id}/state), sans rien importer de la couche
// Carte : c'est le board de la carte qui admet ou refuse un déplacement, côté domaine.
export default defineNuxtConfig({});
