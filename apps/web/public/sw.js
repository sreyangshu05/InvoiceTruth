// Service Worker for InvoiceTruth Push Notifications
// This file should be placed in the public folder

const CACHE_NAME = "invoicetruth-v1";
const STATIC_ASSETS = [
  "/",
  "/manifest.json",
  "/icons/icon-192.png",
  "/icons/icon-512.png",
  "/icons/badge-72.png",
];

// Install event - cache static assets
self.addEventListener("install", (event) => {
  event.waitUntil(
    caches.open(CACHE_NAME).then((cache) => {
      return cache.addAll(STATIC_ASSETS);
    }),
  );
  self.skipWaiting();
});

// Activate event - clean up old caches
self.addEventListener("activate", (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.filter((name) => name !== CACHE_NAME).map((name) => caches.delete(name)),
      );
    }),
  );
  self.clients.claim();
});

// Fetch event - serve from cache, fallback to network
self.addEventListener("fetch", (event) => {
  // Skip non-GET requests
  if (event.request.method !== "GET") return;

  // Skip chrome-extension and other non-http(s) requests
  if (!event.request.url.startsWith("http")) return;

  event.respondWith(
    caches.match(event.request).then((cachedResponse) => {
      if (cachedResponse) {
        return cachedResponse;
      }

      return fetch(event.request).then((response) => {
        // Don't cache non-successful responses
        if (!response || response.status !== 200 || response.type !== "basic") {
          return response;
        }

        // Clone the response
        const responseToCache = response.clone();

        caches.open(CACHE_NAME).then((cache) => {
          cache.put(event.request, responseToCache);
        });

        return response;
      });
    }),
  );
});

// Push event - handle incoming push notifications
self.addEventListener("push", (event) => {
  if (!event.data) {
    console.log("Push event received but no data");
    return;
  }

  try {
    const data = event.data.json();

    const options = {
      body: data.body || "You have a new notification",
      icon: data.icon || "/icons/icon-192.png",
      badge: data.badge || "/icons/badge-72.png",
      image: data.image,
      tag: data.tag || "notification",
      data: data.data || {},
      actions: data.actions || [
        { action: "view", title: "View" },
        { action: "dismiss", title: "Dismiss" },
      ],
      requireInteraction: data.requireInteraction || false,
      silent: data.silent || false,
      timestamp: data.timestamp || Date.now(),
      vibrate: data.vibrate || [200, 100, 200],
    };

    event.waitUntil(self.registration.showNotification(data.title || "InvoiceTruth", options));
  } catch (error) {
    console.error("Failed to parse push data:", error);

    // Fallback notification
    event.waitUntil(
      self.registration.showNotification("InvoiceTruth", {
        body: "You have a new notification",
        icon: "/icons/icon-192.png",
        badge: "/icons/badge-72.png",
      }),
    );
  }
});

// Notification click event
self.addEventListener("notificationclick", (event) => {
  event.notification.close();

  const action = event.action;
  const data = event.notification.data || {};

  if (action === "dismiss") {
    // User dismissed - do nothing
    return;
  }

  // Default action or 'view' action
  const urlToOpen = data.deep_link || "/notifications";

  event.waitUntil(
    clients.matchAll({ type: "window", includeUncontrolled: true }).then((clientList) => {
      // Check if there's already a window open
      for (const client of clientList) {
        if (client.url === urlToOpen && "focus" in client) {
          return client.focus();
        }
      }

      // Open new window
      if (clients.openWindow) {
        return clients.openWindow(urlToOpen);
      }
    }),
  );
});

// Notification close event
self.addEventListener("notificationclose", (event) => {
  const data = event.notification.data || {};

  // Could send analytics here
  console.log("Notification closed:", data.notification_id);
});

// Background sync for offline actions
self.addEventListener("sync", (event) => {
  if (event.tag === "notification-actions") {
    event.waitUntil(syncNotificationActions());
  }
});

async function syncNotificationActions() {
  // Sync any offline notification actions
  console.log("Syncing notification actions...");
}

// Periodic background sync (if supported)
self.addEventListener("periodicsync", (event) => {
  if (event.tag === "notification-check") {
    event.waitUntil(checkForNotifications());
  }
});

async function checkForNotifications() {
  // Could check for new notifications in background
  console.log("Periodic notification check...");
}

// Message event - communicate with main thread
self.addEventListener("message", (event) => {
  if (event.data && event.data.type === "SKIP_WAITING") {
    self.skipWaiting();
  }

  if (event.data && event.data.type === "GET_VERSION") {
    event.ports[0].postMessage({ version: CACHE_NAME });
  }
});
