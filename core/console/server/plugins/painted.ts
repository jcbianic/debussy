// The script of a page starts once the page is painted (utils/painted.ts).
export default defineNitroPlugin((nitro) => {
  nitro.hooks.hook("render:html", (html) => { html.head = paintedFirst(html.head); });
});
