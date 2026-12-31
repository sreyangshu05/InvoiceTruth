import React, { useState } from "react";
import { Bell, BellOff, CheckCircle, AlertCircle, Loader2, Send } from "lucide-react";
import { usePushNotifications } from "../../hooks/usePushNotifications";

export const PushNotificationSettings: React.FC = () => {
  const {
    isSupported,
    permission,
    subscription,
    isSubscribed,
    error,
    loading,
    subscribe,
    unsubscribe,
    sendTestNotification,
  } = usePushNotifications();

  const [testSent, setTestSent] = useState(false);

  if (!isSupported) {
    return (
      <div className="p-6 bg-gray-50 rounded-xl border border-gray-200">
        <div className="flex items-center gap-3">
          <BellOff className="w-8 h-8 text-gray-400" />
          <div>
            <h3 className="font-medium text-gray-900">Push Notifications Not Supported</h3>
            <p className="text-sm text-gray-500 mt-1">
              Your browser doesn't support Web Push notifications. Please use a modern browser
              (Chrome 50+, Firefox 44+, Safari 16+, Edge 17+).
            </p>
          </div>
        </div>
      </div>
    );
  }

  const handleSubscribe = async () => {
    const success = await subscribe();
    if (success) {
      // Success handled in hook
    }
  };

  const handleUnsubscribe = async () => {
    if (window.confirm("Are you sure you want to disable push notifications?")) {
      await unsubscribe();
    }
  };

  const handleTest = async () => {
    const success = await sendTestNotification();
    if (success) {
      setTestSent(true);
      setTimeout(() => setTestSent(false), 3000);
    }
  };

  return (
    <div className="max-w-md mx-auto">
      <div className="bg-white rounded-xl border border-gray-200 p-6">
        <div className="flex items-center gap-3 mb-6">
          <div className="p-3 bg-blue-50 rounded-xl">
            <Bell className="w-6 h-6 text-blue-600" />
          </div>
          <div>
            <h3 className="font-semibold text-gray-900">Push Notifications</h3>
            <p className="text-sm text-gray-500">Receive real-time updates for important events</p>
          </div>
        </div>

        {!isSupported && (
          <div className="p-6 bg-gray-50 rounded-xl border border-gray-200">
            <div className="flex items-center gap-3">
              <BellOff className="w-8 h-8 text-gray-400" />
              <div>
                <h3 className="font-medium text-gray-900">Push Notifications Not Supported</h3>
                <p className="text-sm text-gray-500 mt-1">
                  Your browser doesn't support Web Push notifications. Please use a modern browser
                  (Chrome 50+, Firefox 44+, Safari 16+, Edge 17+).
                </p>
              </div>
            </div>
          </div>
        )}

        {isSupported && (
          <div className="space-y-6">
            {/* Status */}
            <div className="p-6 bg-gray-50 rounded-xl border border-gray-200">
              <div className="flex items-center justify-between">
                <div className="flex items-center gap-3">
                  <div
                    className={`p-3 rounded-xl ${permission === "granted" ? "bg-green-50" : permission === "denied" ? "bg-red-50" : "bg-amber-50"}`}
                  >
                    {permission === "granted" ? (
                      <CheckCircle className="w-5 h-5 text-green-600" />
                    ) : permission === "denied" ? (
                      <AlertCircle className="w-5 h-5 text-red-600" />
                    ) : (
                      <Bell className="w-5 h-5 text-amber-600" />
                    )}
                  </div>
                  <div>
                    <h3 className="font-medium text-gray-900">Permission Status</h3>
                    <p className="text-sm text-gray-500 capitalize">{permission}</p>
                  </div>
                </div>
                <div className="flex items-center gap-2">
                  <span
                    className={`px-2 py-1 rounded-full text-xs font-medium ${
                      permission === "granted"
                        ? "bg-green-100 text-green-800"
                        : permission === "denied"
                          ? "bg-red-100 text-red-800"
                          : "bg-amber-100 text-amber-800"
                    }`}
                  >
                    {permission.charAt(0).toUpperCase() + permission.slice(1)}
                  </span>
                </div>
              </div>

              {/* Subscribe/Unsubscribe Button */}
              <div className="mt-4">
                {!isSubscribed && permission === "granted" && (
                  <button
                    onClick={handleSubscribe}
                    disabled={loading}
                    className="px-6 py-2 bg-blue-600 text-white rounded-lg hover:bg-blue-700 transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    {loading ? (
                      <Loader2 className="w-4 h-4 animate-spin" />
                    ) : (
                      <Bell className="w-4 h-4" />
                    )}
                    Enable push notifications
                  </button>
                )}
                {isSubscribed && (
                  <button
                    onClick={handleUnsubscribe}
                    disabled={loading}
                    className="px-6 py-2 border border-red-300 text-red-600 rounded-lg hover:bg-red-50 transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    <BellOff className="w-4 h-4" />
                    Disable push notifications
                  </button>
                )}
                {isSubscribed && (
                  <button
                    onClick={handleTest}
                    disabled={loading}
                    className="px-4 py-2 border border-gray-300 rounded-lg hover:bg-gray-50 transition-colors disabled:opacity-50 flex items-center justify-center gap-2"
                  >
                    <Send className="w-4 h-4" />
                    {testSent ? "Test notification sent" : "Send test notification"}
                  </button>
                )}
              </div>

              {error && (
                <div className="mt-4 p-4 bg-red-50 border border-red-200 rounded-lg">
                  <div className="flex items-center gap-2 text-red-700">
                    <AlertCircle className="w-5 h-5" />
                    <span className="text-sm">{error}</span>
                  </div>
                  {permission === "denied" && (
                    <p className="mt-2 text-sm text-red-600">
                      To enable notifications, please allow them in your browser settings:
                    </p>
                  )}
                </div>
              )}

              {subscription && (
                <details className="mt-4">
                  <summary className="text-sm text-gray-500 cursor-pointer">
                    Subscription details
                  </summary>
                  <pre className="mt-2 p-3 bg-gray-100 rounded text-xs overflow-x-auto">
                    {JSON.stringify(subscription, null, 2)}
                  </pre>
                </details>
              )}
            </div>

            {/* Browser Instructions */}
            {permission === "denied" && (
              <div className="bg-amber-50 border border-amber-200 rounded-xl p-6">
                <h4 className="font-medium text-amber-800 mb-3">How to enable notifications</h4>
                <div className="grid grid-cols-1 md:grid-cols-2 gap-4 text-sm">
                  <div className="bg-white p-4 rounded-lg border border-amber-200">
                    <h5 className="font-medium text-amber-900 mb-2">Chrome / Edge</h5>
                    <ol className="space-y-1 text-amber-700">
                      <li>1. Click the lock icon ðŸ”’ in the address bar</li>
                      <li>2. Find "Notifications" and change to "Allow"</li>
                      <li>3. Refresh the page</li>
                    </ol>
                  </div>
                  <div className="bg-white p-4 rounded-lg border border-amber-200">
                    <h5 className="font-medium text-amber-900 mb-2">Firefox</h5>
                    <ol className="space-y-1 text-amber-700">
                      <li>1. Click the shield icon ðŸ›¡ï¸ in the address bar</li>
                      <li>2. Turn off "Enhanced Tracking Protection" for this site</li>
                      <li>3. Allow notifications when prompted</li>
                    </ol>
                  </div>
                  <div className="bg-white p-4 rounded-lg border border-amber-200">
                    <h5 className="font-medium text-amber-900 mb-2">Safari (macOS)</h5>
                    <ol className="space-y-1 text-amber-700">
                      <li>1. Safari â†’ Settings â†’ Websites â†’ Notifications</li>
                      <li>2. Find invoicetruth.com and change to "Allow"</li>
                      <li>3. Refresh the page</li>
                    </ol>
                  </div>
                  <div className="bg-white p-4 rounded-lg border border-amber-200">
                    <h5 className="font-medium text-amber-900 mb-2">Safari (iOS 16.4+)</h5>
                    <ol className="space-y-1 text-amber-700">
                      <li>1. Add to Home Screen</li>
                      <li>2. Open from Home Screen</li>
                      <li>3. Allow notifications when prompted</li>
                    </ol>
                  </div>
                </div>
              </div>
            )}
          </div>
        )}
      </div>
    </div>
  );
};

export default PushNotificationSettings;
