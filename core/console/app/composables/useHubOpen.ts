/** Whether the lake is open over the page: the door opens it, the layout shows and closes it. In memory, so a reload never brings it back. */
export const useHubOpen = () => useState("hub-open", () => false);
