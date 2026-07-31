const CACHE_NAME = 'splitly-cache-v4';
const STATIC_CACHE = 'splitly-static-v4';
const DYNAMIC_CACHE = 'splitly-dynamic-v4';

const APP_SHELL = [
  '/',
  '/offline/',
  '/static/css/styles.css',
  '/manifest.json',
  'https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/css/bootstrap.min.css',
  'https://cdn.jsdelivr.net/npm/bootstrap-icons@1.11.3/font/bootstrap-icons.min.css',
  'https://cdn.jsdelivr.net/npm/bootstrap@5.3.3/dist/js/bootstrap.bundle.min.js'
];

// Install Event - Cache App Shell
self.addEventListener('install', (event) => {
  self.skipWaiting();
  event.waitUntil(
    caches.open(CACHE_NAME)
      .then((cache) => {
        return cache.addAll(APP_SHELL);
      })
  );
});

// Activate Event - Clean up old caches
self.addEventListener('activate', (event) => {
  event.waitUntil(
    caches.keys().then((cacheNames) => {
      return Promise.all(
        cacheNames.map((cacheName) => {
          if (![CACHE_NAME, STATIC_CACHE, DYNAMIC_CACHE].includes(cacheName)) {
            return caches.delete(cacheName);
          }
        })
      );
    }).then(() => self.clients.claim())
  );
});

// Fetch Event - Network First for HTML, Cache First for Static
self.addEventListener('fetch', (event) => {
  const request = event.request;
  const url = new URL(request.url);

  // Skip non-GET requests (POST, PUT, DELETE shouldn't be cached)
  if (request.method !== 'GET') return;

  // 1. Static Assets Strategy: Cache First, fallback to Network
  if (url.pathname.startsWith('/static/') || url.pathname.match(/\.(png|jpg|jpeg|svg|gif|woff2|woff|css|js)$/)) {
    event.respondWith(
      caches.match(request).then((cachedResponse) => {
        if (cachedResponse) return cachedResponse;
        return fetch(request).then((networkResponse) => {
          return caches.open(STATIC_CACHE).then((cache) => {
            cache.put(request, networkResponse.clone());
            return networkResponse;
          });
        });
      })
    );
    return;
  }

  // 2. Navigation / API Strategy: Network First, fallback to Cache, fallback to Offline page
  event.respondWith(
    fetch(request)
      .then((response) => {
        // Cache successful network responses
        if (response.status === 200 && request.headers.get('accept').includes('text/html')) {
          const responseClone = response.clone();
          caches.open(DYNAMIC_CACHE).then((cache) => {
            cache.put(request, responseClone);
          });
        }
        return response;
      })
      .catch(() => {
        // Network failed, try dynamic cache
        return caches.match(request).then((cachedResponse) => {
          if (cachedResponse) {
            return cachedResponse;
          }
          // If HTML request, fallback to offline page
          if (request.headers.get('accept').includes('text/html')) {
            return caches.match('/offline/');
          }
        });
      })
  );
});

// ==========================================
// PUSH NOTIFICATIONS SCAFFOLDING
// ==========================================

self.addEventListener('push', (event) => {
  if (event.data) {
    const data = event.data.json();
    const options = {
      body: data.body,
      icon: '/static/pwa/icons/icon-192x192.png',
      badge: '/static/pwa/icons/icon-72x72.png',
      data: data.url || '/'
    };
    event.waitUntil(
      self.registration.showNotification(data.title, options)
    );
  }
});

self.addEventListener('notificationclick', (event) => {
  event.notification.close();
  event.waitUntil(
    clients.matchAll({ type: 'window' }).then((windowClients) => {
      // Check if there is already a window/tab open with the target URL
      for (let i = 0; i < windowClients.length; i++) {
        const client = windowClients[i];
        if (client.url === event.notification.data && 'focus' in client) {
          return client.focus();
        }
      }
      // If no window is open, open a new one
      if (clients.openWindow) {
        return clients.openWindow(event.notification.data);
      }
    })
  );
});
