// `<BaseCardTile>`, live a little after its page when it is off screen (utils/later.ts): a board draws a hundred of them.
import { later } from "../../utils/later.ts";
import CardTile from "./CardTile.vue";

export default later(CardTile);
