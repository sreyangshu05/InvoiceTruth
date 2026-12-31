import { useCallback, useEffect, useMemo, useState } from "react";

import { NotificationCenter } from "@/components/notifications/NotificationCenter";
import { PushNotificationSettings } from "@/components/notifications/PushNotificationSettings";
import { apiClient } from "@/lib/api";
import { useLocation } from "react-router";
import { Breadcrumb, resolvePageBreadcrumb } from "@/components/layout";

type Preference = {
  preference_id: string;
  channel: string;
  category: string;
  enabled: boolean;
  frequency: string;
  quiet_hours_start: string | null;
  quiet_hours_end: string | null;
  timezone: string;
};
type Tab = "center" | "push" | "preferences";

const categories = [
  "security",
  "approval",
  "document",
  "payment",
  "discrepancy",
  "delivery",
  "investigation",
  "evidence",
  "integration",
  "billing",
  "analytics",
  "marketing",
  "feature_announcement",
];
const channels = ["in_app", "email", "digest"];
const inputClass = "rounded-lg border border-gray-300 bg-white px-3 py-2 text-sm text-gray-900";

export function NotificationSettingsPage() {
  const { pathname } = useLocation();
  const [activeTab, setActiveTab] = useState<Tab>("center");
  const [preferences, setPreferences] = useState<Preference[]>([]);
  const [loading, setLoading] = useState(false);
  const [saving, setSaving] = useState("");
  const [error, setError] = useState("");
  const [notice, setNotice] = useState("");

  const loadPreferences = useCallback(async () => {
    setLoading(true);
    setError("");
    try {
      const response = await apiClient.get<Preference[]>("/notifications/preferences");
      setPreferences(response.data);
    } catch {
      setError(
        "Notification preferences could not be loaded. Check your organization session and try again.",
      );
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (activeTab === "preferences") void loadPreferences();
  }, [activeTab, loadPreferences]);

  const preferenceMap = useMemo(
    () =>
      new Map(
        preferences.map((preference) => [
          `${preference.channel}:${preference.category}`,
          preference,
        ]),
      ),
    [preferences],
  );

  async function savePreference(channel: string, category: string, patch: Partial<Preference>) {
    const key = `${channel}:${category}`;
    const current = preferenceMap.get(key);
    const next = {
      channel,
      category,
      enabled: patch.enabled ?? current?.enabled ?? true,
      frequency: patch.frequency ?? current?.frequency ?? "immediate",
      quiet_hours_start: patch.quiet_hours_start ?? current?.quiet_hours_start ?? null,
      quiet_hours_end: patch.quiet_hours_end ?? current?.quiet_hours_end ?? null,
      timezone: patch.timezone ?? current?.timezone ?? "UTC",
    };
    setSaving(key);
    setError("");
    setNotice("");
    try {
      const response = await apiClient.put<Preference>(
        `/notifications/preferences/${encodeURIComponent(channel)}/${encodeURIComponent(category)}`,
        next,
      );
      setPreferences((items) => [
        ...items.filter((item) => !(item.channel === channel && item.category === category)),
        response.data,
      ]);
      setNotice("Preference saved.");
    } catch (cause) {
      const detail = (cause as { response?: { data?: { detail?: string } } }).response?.data
        ?.detail;
      setError(detail || "This preference could not be saved.");
    } finally {
      setSaving("");
    }
  }

  return (
    <main className="min-h-screen bg-gray-50">
      <div className="px-6 pt-4">
        <Breadcrumb items={resolvePageBreadcrumb(pathname)} />
      </div>
      <nav
        className="flex flex-wrap gap-2 border-b border-gray-200 bg-white px-6"
        aria-label="Notification settings"
      >
        {(["center", "push", "preferences"] as const).map((tab) => (
          <button
            key={tab}
            type="button"
            onClick={() => setActiveTab(tab)}
            aria-current={activeTab === tab ? "page" : undefined}
            className={`px-4 py-3 text-sm font-medium ${activeTab === tab ? "border-b-2 border-blue-700 text-blue-800" : "text-gray-600 hover:text-gray-900"}`}
          >
            {tab === "center"
              ? "Notification center"
              : tab === "push"
                ? "Push notifications"
                : "Preferences"}
          </button>
        ))}
      </nav>
      {activeTab === "center" && <NotificationCenter />}
      {activeTab === "push" && (
        <div className="p-6">
          <PushNotificationSettings />
        </div>
      )}
      {activeTab === "preferences" && (
        <section
          className="mx-auto max-w-5xl space-y-5 p-6"
          aria-labelledby="notification-preferences-title"
        >
          <div>
            <h1 id="notification-preferences-title" className="text-2xl font-bold text-gray-900">
              Notification preferences
            </h1>
            <p className="mt-1 text-sm text-gray-600">
              Choose channels and delivery frequency for each notification category.
            </p>
          </div>
          {error && (
            <p
              role="alert"
              className="rounded-lg border border-red-300 bg-red-50 p-3 text-sm text-red-800"
            >
              {error}
            </p>
          )}
          {notice && (
            <p
              role="status"
              className="rounded-lg border border-green-300 bg-green-50 p-3 text-sm text-green-800"
            >
              {notice}
            </p>
          )}
          {loading ? (
            <p role="status" className="rounded-xl bg-white p-6 text-sm text-gray-600">
              Loading preferences…
            </p>
          ) : (
            <div className="overflow-x-auto rounded-xl border border-gray-200 bg-white">
              <table className="w-full text-left text-sm">
                <thead className="bg-gray-50 text-xs uppercase text-gray-600">
                  <tr>
                    <th className="p-3">Category</th>
                    <th className="p-3">Channel</th>
                    <th className="p-3">Enabled</th>
                    <th className="p-3">Frequency</th>
                    <th className="p-3">Quiet hours</th>
                  </tr>
                </thead>
                <tbody>
                  {categories.flatMap((category) =>
                    channels.map((channel) => {
                      const key = `${channel}:${category}`;
                      const preference = preferenceMap.get(key);
                      const defaultFrequency =
                        channel === "in_app"
                          ? "immediate"
                          : channel === "email"
                            ? ["security", "approval", "payment", "discrepancy"].includes(category)
                              ? "digest_daily"
                              : "never"
                            : "digest_daily";
                      const frequency = preference?.frequency ?? defaultFrequency;
                      return (
                        <tr key={key} className="border-t border-gray-100">
                          <td className="p-3 font-medium text-gray-900">{category}</td>
                          <td className="p-3 text-gray-700">{channel.replaceAll("_", " ")}</td>
                          <td className="p-3">
                            <input
                              aria-label={`${category} ${channel} enabled`}
                              type="checkbox"
                              checked={preference?.enabled ?? true}
                              disabled={saving === key}
                              onChange={(event) =>
                                void savePreference(channel, category, {
                                  enabled: event.target.checked,
                                })
                              }
                            />
                          </td>
                          <td className="p-3">
                            <select
                              aria-label={`${category} ${channel} frequency`}
                              className={inputClass}
                              value={frequency}
                              disabled={saving === key}
                              onChange={(event) =>
                                void savePreference(channel, category, {
                                  frequency: event.target.value,
                                })
                              }
                            >
                              {["immediate", "digest_daily", "digest_weekly", "never"].map(
                                (value) => (
                                  <option key={value} value={value}>
                                    {value.replaceAll("_", " ")}
                                  </option>
                                ),
                              )}
                            </select>
                          </td>
                          <td className="p-3 text-gray-600">
                            {preference?.quiet_hours_start && preference?.quiet_hours_end
                              ? `${preference.quiet_hours_start}–${preference.quiet_hours_end} (${preference.timezone})`
                              : "None"}
                          </td>
                        </tr>
                      );
                    }),
                  )}
                </tbody>
              </table>
            </div>
          )}
        </section>
      )}
    </main>
  );
}

export default NotificationSettingsPage;
