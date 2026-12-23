import type { Tongue } from "./format.ts";
import { tk, type MessageKey } from "./i18n.ts";

/** A post as the bricks give it: its function (a word) and the label of what it holds, a card type's or a state's, empty when the function says it whole. */
export type Post = { function: string; post: string };

const HELD: Record<string, MessageKey> = { handler: tk("shell.post.handler"), "stage-steward": tk("shell.post.stageSteward") };
const WHOLE: Record<string, MessageKey> = {
  "instance-steward": tk("shell.post.instanceSteward"), "board-steward": tk("shell.post.boardSteward"), "task-steward": tk("shell.post.taskSteward"), "lot-steward": tk("shell.post.lotSteward"),
};

/** What a person reads of a post: the one sentence of it, everywhere. A function the console does not know reads by its label, else its word. */
export const postSaid = ({ function: of, post }: Post, { t, label }: Tongue): string => {
  if (HELD[of]) return t(HELD[of], { label: post });
  return WHOLE[of] ? label(WHOLE[of]) : post || of;
};
