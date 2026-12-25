// `<BaseNearTile>`, live a little after its page when it is off screen (utils/later.ts): a board draws a hundred of them. To who draws it, it is a
// `<BaseCardTile>` told whether it is drawn `whole` at once; it says the tile's events, which it hands down.
import type { AllowedComponentProps, VNodeProps } from "vue";
import { later } from "../../utils/later.ts";
import CardTile from "./CardTile.vue";
import NearTile from "./NearTile.vue";

type Tile = InstanceType<typeof CardTile>;
type LaterTile = new () => { $props: Tile["$props"] & { whole?: boolean } & VNodeProps & AllowedComponentProps; $slots: Tile["$slots"] };

export default later(NearTile, (CardTile as { emits?: string[] }).emits) as unknown as LaterTile;
