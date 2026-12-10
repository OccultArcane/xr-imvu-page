/* Removes the service worker an earlier version of this site registered.
 *
 * The page served from this address is now one document that reads its own
 * pictures and status, so nothing here needs a worker, and nothing here needs a
 * cached copy of a page. The old worker only ever kept `offline.html`, to stand
 * in when the server did not answer.
 *
 * Deleting this file would not take that worker away: a browser that cannot
 * fetch the script keeps running the one it already has, for good. So the file
 * stays at the address those browsers ask for, with one job: clear what it
 * cached, then remove itself from the browser. Nothing registers it -- no page
 * on this site asks for a service worker any more -- so a browser that never ran
 * the old page is never affected.
 *
 * Once no browser can still be holding the old registration (the old page was
 * replaced on 10 December 2026), this file can be deleted as well.
 */

// only this site's own caches: the same host can serve other projects, and their
// caches are not this file's to drop
const PREFIX = "xr-";

self.addEventListener("install", () => {
  // take over at once, so the tab that fetched this file is not left waiting
  self.skipWaiting();
});

self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches
      .keys()
      .then((keys) => Promise.all(keys.filter((key) => key.indexOf(PREFIX) === 0).map((key) => caches.delete(key))))
      .then(() => self.registration.unregister())
      .catch(() => {})
  );
});
