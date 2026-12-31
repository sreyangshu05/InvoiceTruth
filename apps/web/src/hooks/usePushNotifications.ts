import { useState, useEffect, useCallback } from "react";
import { useAuth } from "../contexts/useAuth";

interface PushSubscription {
  endpoint: string;
  keys: {
    p256dh: string;
    auth: string;
  };
}

interface PushNotificationState {
  isSupported: boolean;
  permission: NotificationPermission;
  subscription: PushSubscription | null;
  isSubscribed: boolean;
  error: string | null;
}

export function usePushNotifications() {
  const { user } = useAuth();

  const [state, setState] = useState<PushNotificationState>({
    isSupported: false,
    permission: "default",
    subscription: null,
    isSubscribed: false,
    error: null,
  });

  const [loading, setLoading] = useState(false);

  // Check browser support
  useEffect(() => {
    const isSupported = "serviceWorker" in navigator && "PushManager" in window;
    setState((prev) => ({ ...prev, isSupported }));

    if (isSupported && "Notification" in window) {
      setState((prev) => ({ ...prev, permission: Notification.permission }));
    }
  }, []);

  // Check existing subscription
  const checkSubscription = useCallback(async () => {
    if (!state.isSupported || !user) return;

    try {
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.getSubscription();

      if (subscription) {
        const p256dh = arrayBufferToBase64Url(subscription.getKey("p256dh")!);
        const auth = arrayBufferToBase64Url(subscription.getKey("auth")!);

        setState((prev) => ({
          ...prev,
          subscription: {
            endpoint: subscription.endpoint,
            keys: { p256dh, auth },
          },
          isSubscribed: true,
        }));
      } else {
        setState((prev) => ({ ...prev, isSubscribed: false, subscription: null }));
      }
    } catch (error) {
      console.error("Failed to check push subscription:", error);
    }
  }, [state.isSupported, user]);

  useEffect(() => {
    if (state.isSupported && user) {
      checkSubscription();
    }
  }, [user, state.isSupported, checkSubscription]);

  // Subscribe to push notifications
  const subscribe = useCallback(async () => {
    if (!state.isSupported || !user) return false;

    setLoading(true);
    setState((prev) => ({ ...prev, error: null }));

    try {
      // Request notification permission
      const permission = await Notification.requestPermission();
      setState((prev) => ({ ...prev, permission }));

      if (permission !== "granted") {
        throw new Error("Notification permission denied");
      }

      // Get VAPID public key
      const vapidResponse = await fetch("/api/v1/notifications/push/vapid-key", {
        headers: {},
      });

      if (!vapidResponse.ok) {
        throw new Error("Failed to get VAPID key");
      }

      const { public_key } = await vapidResponse.json();

      // Convert VAPID key to Uint8Array
      const applicationServerKey = Uint8Array.from(urlBase64ToUint8Array(public_key)).buffer;

      // Register service worker
      const registration = await navigator.serviceWorker.register("/sw.js");
      await navigator.serviceWorker.ready;

      // Subscribe to push
      const subscription = await registration.pushManager.subscribe({
        userVisibleOnly: true,
        applicationServerKey,
      });

      // Send subscription to server
      const p256dh = arrayBufferToBase64Url(subscription.getKey("p256dh")!);
      const auth = arrayBufferToBase64Url(subscription.getKey("auth")!);

      const response = await fetch("/api/v1/notifications/push/subscribe", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          endpoint: subscription.endpoint,
          keys: { p256dh, auth },
        }),
      });

      if (!response.ok) {
        throw new Error("Failed to register subscription on server");
      }

      const p256dhKey = arrayBufferToBase64Url(subscription.getKey("p256dh")!);
      const authKey = arrayBufferToBase64Url(subscription.getKey("auth")!);

      setState((prev) => ({
        ...prev,
        subscription: {
          endpoint: subscription.endpoint,
          keys: { p256dh: p256dhKey, auth: authKey },
        },
        isSubscribed: true,
        permission: "granted",
      }));

      return true;
    } catch (error) {
      const errorMessage = error instanceof Error ? error.message : "Failed to subscribe";
      setState((prev) => ({ ...prev, error: errorMessage }));
      console.error("Push subscription failed:", error);
      return false;
    } finally {
      setLoading(false);
    }
  }, [state.isSupported, user]);

  // Unsubscribe from push notifications
  const unsubscribe = useCallback(async () => {
    if (!state.subscription || !user) return false;

    setLoading(true);

    try {
      const registration = await navigator.serviceWorker.ready;
      const subscription = await registration.pushManager.getSubscription();

      if (subscription) {
        await subscription.unsubscribe();
      }

      // Notify server
      await fetch("/api/v1/notifications/push/unsubscribe", {
        method: "DELETE",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({ endpoint: state.subscription!.endpoint }),
      });

      setState((prev) => ({
        ...prev,
        subscription: null,
        isSubscribed: false,
      }));

      return true;
    } catch (error) {
      console.error("Push unsubscription failed:", error);
      return false;
    } finally {
      setLoading(false);
    }
  }, [state.subscription, user]);

  // Send test notification
  const sendTestNotification = useCallback(async () => {
    if (!user) return;

    try {
      const response = await fetch("/api/v1/notifications/push/test", {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
        },
        body: JSON.stringify({
          title: "Test Notification",
          body: "This is a test push notification from InvoiceTruth",
          tag: "test",
        }),
      });

      return response.ok;
    } catch (error) {
      console.error("Failed to send test push:", error);
      return false;
    }
  }, [user]);

  return {
    ...state,
    loading,
    subscribe,
    unsubscribe,
    sendTestNotification,
    checkSubscription,
  };
}

// Helper functions
function arrayBufferToBase64Url(buffer: ArrayBuffer): string {
  const bytes = new Uint8Array(buffer);
  let binary = "";
  for (let i = 0; i < bytes.length; i++) {
    binary += String.fromCharCode(bytes[i]);
  }
  return btoa(binary).replace(/\+/g, "-").replace(/\//g, "_").replace(/=/g, "");
}

function urlBase64ToUint8Array(base64String: string): Uint8Array {
  const padding = "=".repeat((4 - (base64String.length % 4)) % 4);
  const base64 = (base64String + padding).replace(/-/g, "+").replace(/_/g, "/");
  const rawData = atob(base64);
  const outputArray = new Uint8Array(rawData.length);
  for (let i = 0; i < rawData.length; ++i) {
    outputArray[i] = rawData.charCodeAt(i);
  }
  return outputArray;
}
