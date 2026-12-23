// The read a card's page is drawn from, written once: its composables hold it, and the page's meta asks it ahead (`reads`, useRead).
export const cardReads = (api = useCardsApi()) => ({
  detail: (id: string) => ({ key: `card-${id}`, fetch: () => api.detail(id) }),
});
