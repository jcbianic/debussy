// The console's service worker (proposal 2026-10-04-d34): it only shows the
// Guildery's pushes (bin/push: {title, body, url}) and, on a touch, brings the
// open console to the front at that url, or opens it. No cache, no fetch handler.
"use strict";
self.addEventListener("install", () => self.skipWaiting());
self.addEventListener("activate", e => e.waitUntil(self.clients.claim()));

self.addEventListener("push", e => {
  let d = {};
  try { d = e.data ? e.data.json() : {}; } catch { d = {body: e.data ? e.data.text() : ""}; }
  e.waitUntil(self.registration.showNotification(d.title || "Guildery",
    {body: d.body || "", icon: "/logo.png", data: {url: d.url || "/"}}));
});

self.addEventListener("notificationclick", e => {
  e.notification.close();
  const url = new URL((e.notification.data || {}).url || "/", self.location.origin);
  if (url.origin !== self.location.origin) return;   // the console only
  e.waitUntil(self.clients.matchAll({type: "window", includeUncontrolled: true}).then(cs => {
    const c = cs.find(w => new URL(w.url).origin === url.origin);
    if (!c) return self.clients.openWindow(url.href);
    return c.focus().then(w => w && w.url !== url.href ? w.navigate(url.href) : w).catch(() => {});
  }));
});
