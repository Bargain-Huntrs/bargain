// Firebase Cloud Messaging (web push notifications). Phone OTP verification
// moved to Telnyx Verify via the API (/auth/phone/*) — firebase/auth is no
// longer imported here.
import { initializeApp, getApps } from "firebase/app";
import { getMessaging, getToken, onMessage, isSupported } from "firebase/messaging";

const firebaseConfig = {
  apiKey: process.env.NEXT_PUBLIC_FIREBASE_API_KEY,
  authDomain: process.env.NEXT_PUBLIC_FIREBASE_AUTH_DOMAIN,
  projectId: process.env.NEXT_PUBLIC_FIREBASE_PROJECT_ID,
  storageBucket: process.env.NEXT_PUBLIC_FIREBASE_STORAGE_BUCKET,
  messagingSenderId: process.env.NEXT_PUBLIC_FIREBASE_MESSAGING_SENDER_ID,
  appId: process.env.NEXT_PUBLIC_FIREBASE_APP_ID,
};

const vapidKey = process.env.NEXT_PUBLIC_FIREBASE_VAPID_KEY;

let messaging: ReturnType<typeof getMessaging> | null = null;

function getFirebaseApp() {
  if (getApps().length > 0) return getApps()[0];
  return initializeApp(firebaseConfig);
}

export async function initMessaging() {
  if (typeof window === "undefined") return null;
  const supported = await isSupported();
  if (!supported) return null;
  const app = getFirebaseApp();
  messaging = getMessaging(app);
  return messaging;
}

export async function requestNotificationPermission(): Promise<NotificationPermission> {
  if (typeof window === "undefined" || !("Notification" in window)) {
    return "denied";
  }
  return await Notification.requestPermission();
}

async function getRootServiceWorkerRegistration(): Promise<ServiceWorkerRegistration | null> {
  if (typeof window === "undefined" || !("serviceWorker" in navigator)) return null;
  try {
    // next-pwa registers the root-scope service worker. FCM listeners are
    // imported into that same worker, so browser push and PWA caching share
    // one registration instead of fighting for the root scope.
    const existing = await navigator.serviceWorker.getRegistration("/");
    if (existing) return existing;
    return await Promise.race<ServiceWorkerRegistration | null>([
      navigator.serviceWorker.ready,
      new Promise((resolve) => setTimeout(() => resolve(null), 5000)),
    ]);
  } catch (err) {
    console.error("Failed to resolve root service worker:", err);
    return null;
  }
}

export async function getFCMToken(): Promise<string | null> {
  if (!messaging) {
    await initMessaging();
  }
  if (!messaging) return null;

  try {
    const serviceWorkerRegistration = await getRootServiceWorkerRegistration();
    if (!serviceWorkerRegistration) return null;
    const token = await getToken(messaging, {
      vapidKey: vapidKey,
      serviceWorkerRegistration,
    });
    return token;
  } catch (err) {
    console.error("Failed to get FCM token:", err);
    return null;
  }
}

export function onMessageListener(callback: (payload: any) => void) {
  // The settings page installs this listener before the user presses Enable,
  // so messaging is often not initialized yet. Initialize lazily instead of
  // silently never attaching the foreground-message handler.
  void (async () => {
    if (!messaging) {
      await initMessaging();
    }
    if (messaging) {
      onMessage(messaging, callback);
    }
  })();
}

export { vapidKey };
