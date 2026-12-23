// The router puts the reader back where he had scrolled the page he returns to (Back, Forward). Its long lists are drawn down to that place first
// (utils/fromTop.ts), or a page still too short would leave him at its end. Done once the app is mounted: Nuxt gives the router its own scroll before.
export default defineNuxtPlugin((nuxtApp) => {
  nuxtApp.hook("app:mounted", () => {
    const { options } = useRouter();
    const scroll = options.scrollBehavior;
    options.scrollBehavior = async (to, from, left) => {
      const place = await scroll?.(to, from, left);
      if (place && left) await listsDrawnTo(left.top);
      return place;
    };
  });
});
