// The most a person may type where the console asks it (a session's title, a board's id…), the domain's own numbers, served by the gateway
// (GET /limits) so the console never copies them. They do not change while Debussy runs: read once, shared under the key "limits", never
// polled. A page passes them to its presenters as props.
import type { Schemas } from "~/utils/gateway.gen";

export const limitsRead = (gateway = useGateway()) => ({ key: "limits", fetch: () => gateway<Schemas["Limits"]>("/api/limits") });

export function useLimits() {
  const asyncData = useRead(...readOf(limitsRead()));
  /** To await in `<script setup>` so that the first read is done on the server. */
  const ready = asyncData.then(() => undefined);
  return { ready, limits: asyncData.data };
}
