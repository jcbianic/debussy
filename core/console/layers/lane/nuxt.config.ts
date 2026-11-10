// The console's Lane brick: a Nuxt layer (registered on its own, like every folder of layers/). Its pages are the orchestrators (a
// board's lanes and a lane, under the board's route: /boards/<board>/lanes, /boards/<board>/lanes/<id>), its components (components/lane/)
// presenters, its composables the deep modules that speak to the gateway, utils/lanes.ts its pure model. It carries no CSS: the look
// lives in the shell's app/assets/css/.
export default defineNuxtConfig({});
