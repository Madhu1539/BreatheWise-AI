"use client";
import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/authStore";
import BottomNav from "@/components/ui/BottomNav";
import api from "@/lib/api";
import { Settings, User, Download, Trash2, LogOut, Globe, AlertTriangle, CheckCircle2, Bell, Plus } from "lucide-react";

interface UserProfile {
  id: string;
  email: string;
  name: string;
  preferred_language?: string;
  created_at?: string;
}

interface AlertSub {
  id: string;
  naqi_threshold: number;
  channel: string;
  is_active: boolean;
}

export default function SettingsPage() {
  const router = useRouter();
  const { accessToken, clearTokens } = useAuthStore();
  const [profile, setProfile] = useState<UserProfile | null>(null);
  const [loading, setLoading] = useState(true);
  const [exporting, setExporting] = useState(false);
  const [showDeleteModal, setShowDeleteModal] = useState(false);
  const [deleteConfirmText, setDeleteConfirmText] = useState("");
  const [deleting, setDeleting] = useState(false);
  const [language, setLanguage] = useState("en");
  const [alerts, setAlerts] = useState<AlertSub[]>([]);
  const [threshold, setThreshold] = useState(200);
  const [creatingAlert, setCreatingAlert] = useState(false);
  const [notice, setNotice] = useState<{ type: "ok" | "err"; text: string } | null>(null);

  const loadAlerts = useCallback(async () => {
    try {
      const res = (await api.alerts.list()) as { alerts?: AlertSub[] };
      setAlerts(res.alerts || []);
    } catch {
      /* ignore */
    }
  }, []);

  useEffect(() => {
    if (!accessToken) {
      router.push("/auth/login");
      return;
    }

    let cancelled = false;
    Promise.all([api.auth.me(), api.alerts.list().catch(() => ({ alerts: [] }))])
      .then(([user, alertRes]) => {
        if (cancelled) return;
        const u = user as UserProfile;
        setProfile(u);
        if (u.preferred_language) {
          setLanguage(u.preferred_language);
        }
        setAlerts(((alertRes as { alerts?: AlertSub[] })?.alerts) || []);
      })
      .catch(() => {
        // handled by api.ts
      })
      .finally(() => {
        if (!cancelled) setLoading(false);
      });

    return () => {
      cancelled = true;
    };
  }, [accessToken, router]);

  useEffect(() => {
    if (!showDeleteModal) return;
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowDeleteModal(false);
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [showDeleteModal]);

  const handleLanguageChange = async (newLang: string) => {
    setLanguage(newLang);
    setNotice(null);
    try {
      await api.auth.updateMe({ preferred_language: newLang });
      setNotice({ type: "ok", text: `Language preference saved (${newLang === "hi" ? "Hindi" : "English"}).` });
    } catch {
      setNotice({ type: "err", text: "Could not save language preference." });
    }
  };

  const handleCreateAlert = async () => {
    setCreatingAlert(true);
    setNotice(null);
    const getCoords = (): Promise<{ lat: number; lon: number }> =>
      new Promise((resolve) => {
        if (navigator.geolocation) {
          navigator.geolocation.getCurrentPosition(
            (p) => resolve({ lat: p.coords.latitude, lon: p.coords.longitude }),
            () => resolve({ lat: 28.6139, lon: 77.209 }),
            { enableHighAccuracy: false, timeout: 6000, maximumAge: 300000 }
          );
        } else {
          resolve({ lat: 28.6139, lon: 77.209 });
        }
      });
    try {
      const { lat, lon } = await getCoords();
      await api.alerts.create({ naqi_threshold: threshold, lat, lon, channel: "push" });
      await loadAlerts();
      setNotice({ type: "ok", text: `Alert enabled when NAQI exceeds ${threshold}.` });
    } catch {
      setNotice({ type: "err", text: "Failed to add alert subscription." });
    } finally {
      setCreatingAlert(false);
    }
  };

  const handleDeleteAlert = async (id: string) => {
    try {
      await api.alerts.remove(id);
      setAlerts((prev) => prev.filter((a) => a.id !== id));
    } catch {
      setNotice({ type: "err", text: "Could not remove alert." });
    }
  };

  const handleSignOut = () => {
    clearTokens();
    router.push("/auth/login");
  };

  const handleExportData = async () => {
    if (!accessToken) return;
    setExporting(true);
    setNotice(null);
    try {
      const res = await api.privacy.exportArchive();
      if (!res.ok) throw new Error("Export failed");
      const blob = await res.blob();
      const url = window.URL.createObjectURL(blob);
      const a = document.createElement("a");
      a.href = url;
      a.download = `breathewise-export-${new Date().toISOString().slice(0, 10)}.json`;
      document.body.appendChild(a);
      a.click();
      window.URL.revokeObjectURL(url);
      document.body.removeChild(a);
      setNotice({ type: "ok", text: "Personal data archive downloaded." });
    } catch {
      setNotice({ type: "err", text: "Failed to export data. Please try again later." });
    } finally {
      setExporting(false);
    }
  };

  const handleDeleteAccount = async () => {
    if (deleteConfirmText.trim().toLowerCase() !== "delete") return;
    if (!accessToken) return;
    setDeleting(true);
    setNotice(null);
    try {
      await api.privacy.deleteAccount();
      clearTokens();
      router.push("/");
    } catch {
      setShowDeleteModal(false);
      setNotice({ type: "err", text: "Failed to delete account. Please try again." });
    } finally {
      setDeleting(false);
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 pb-20">
      <header className="bg-white border-b border-gray-200 px-4 py-4 sticky top-0 z-10">
        <div className="max-w-lg mx-auto flex items-center gap-2">
          <Settings className="w-5 h-5 text-sky-600" aria-hidden="true" />
          <h1 className="text-lg font-bold text-gray-900">Settings & Privacy</h1>
        </div>
      </header>

      <main className="max-w-lg mx-auto p-4 space-y-4">
        {notice && (
          <div
            role={notice.type === "err" ? "alert" : "status"}
            className={`rounded-xl p-3 text-xs flex items-center gap-2 border ${
              notice.type === "ok"
                ? "bg-emerald-50 border-emerald-200 text-emerald-800"
                : "bg-red-50 border-red-200 text-red-700"
            }`}
          >
            {notice.type === "ok" ? (
              <CheckCircle2 className="w-4 h-4 shrink-0" aria-hidden="true" />
            ) : (
              <AlertTriangle className="w-4 h-4 shrink-0" aria-hidden="true" />
            )}
            <span>{notice.text}</span>
          </div>
        )}

        <div className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200 flex items-center gap-3">
          <div className="w-12 h-12 rounded-full bg-sky-100 text-sky-800 flex items-center justify-center font-bold text-lg">
            {profile?.name ? profile.name[0].toUpperCase() : <User className="w-6 h-6" aria-hidden="true" />}
          </div>
          <div className="flex-1 min-w-0">
            <h2 className="text-sm font-bold text-gray-900 truncate">
              {loading ? "Loading..." : profile?.name || "BreatheWise User"}
            </h2>
            <p className="text-xs text-gray-600 truncate">{profile?.email || ""}</p>
          </div>
        </div>

        <section className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200 space-y-3">
          <h3 className="text-xs font-bold text-gray-600 uppercase tracking-wider">Preferences</h3>
          <div className="flex items-center justify-between">
            <label htmlFor="pref-language" className="flex items-center gap-2 text-xs font-medium text-gray-700">
              <Globe className="w-4 h-4 text-gray-500" aria-hidden="true" />
              <span>Language / भाषा</span>
            </label>
            <select
              id="pref-language"
              value={language}
              onChange={(e) => handleLanguageChange(e.target.value)}
              className="text-xs border border-gray-300 rounded-lg px-2.5 py-1.5 text-gray-800 bg-white focus:outline-none focus:border-sky-600"
            >
              <option value="en">English</option>
              <option value="hi">हिंदी (Hindi)</option>
            </select>
          </div>
        </section>

        <section className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200 space-y-3">
          <h3 className="text-xs font-bold text-gray-600 uppercase tracking-wider flex items-center gap-1.5">
            <Bell className="w-3.5 h-3.5 text-sky-600" aria-hidden="true" />
            AQI Threshold Alerts
          </h3>
          <div className="flex items-center gap-2">
            <label htmlFor="alert-threshold" className="text-xs text-gray-700 whitespace-nowrap">
              Notify when NAQI &ge;
            </label>
            <select
              id="alert-threshold"
              value={threshold}
              onChange={(e) => setThreshold(Number(e.target.value))}
              className="flex-1 text-xs border border-gray-300 rounded-lg px-2.5 py-1.5 bg-white text-gray-800"
            >
              <option value={100}>100 (Moderate)</option>
              <option value={200}>200 (Poor)</option>
              <option value={300}>300 (Very Poor)</option>
              <option value={400}>400 (Severe)</option>
            </select>
            <button
              type="button"
              onClick={handleCreateAlert}
              disabled={creatingAlert}
              className="inline-flex items-center gap-1 px-3 py-1.5 bg-sky-600 text-white text-xs font-semibold rounded-lg hover:bg-sky-700 disabled:opacity-50"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              {creatingAlert ? "Adding..." : "Add Alert"}
            </button>
          </div>
          {alerts.length > 0 ? (
            <ul className="space-y-2 pt-1">
              {alerts.map((al) => (
                <li key={al.id} className="flex items-center justify-between text-xs bg-gray-50 border border-gray-200 rounded-lg px-3 py-2">
                  <span className="font-medium text-gray-800">
                    Alert at NAQI &ge; {al.naqi_threshold} ({al.channel})
                  </span>
                  <button
                    type="button"
                    aria-label={`Delete alert at NAQI ${al.naqi_threshold}`}
                    onClick={() => handleDeleteAlert(al.id)}
                    className="text-red-600 hover:text-red-800 font-medium"
                  >
                    Remove
                  </button>
                </li>
              ))}
            </ul>
          ) : (
            <p className="text-xs text-gray-600">No active alerts configured yet.</p>
          )}
        </section>

        <section className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200 space-y-3">
          <h3 className="text-xs font-bold text-gray-600 uppercase tracking-wider">Privacy & Control</h3>
          <p className="text-xs text-gray-600 leading-relaxed">
            Per India DPDP Act and BreatheWise privacy policies, you have complete ownership of your personal mobility, household health, and exposure records.
          </p>

          <button
            type="button"
            onClick={handleExportData}
            disabled={exporting}
            className="w-full flex items-center justify-between px-3 py-2.5 rounded-xl border border-gray-300 hover:bg-gray-50 text-xs font-medium text-gray-800 disabled:opacity-50"
          >
            <span className="flex items-center gap-2">
              <Download className="w-4 h-4 text-gray-600" aria-hidden="true" />
              <span>{exporting ? "Exporting data..." : "Download Personal Data Archive"}</span>
            </span>
            <span className="text-[11px] text-gray-600 font-semibold">JSON</span>
          </button>

          <button
            type="button"
            onClick={() => setShowDeleteModal(true)}
            className="w-full flex items-center justify-between px-3 py-2.5 rounded-xl border border-red-200 bg-red-50/60 hover:bg-red-50 text-xs font-medium text-red-700"
          >
            <span className="flex items-center gap-2">
              <Trash2 className="w-4 h-4 text-red-600" aria-hidden="true" />
              <span>Delete Account & Erase All Records</span>
            </span>
          </button>
        </section>

        <div className="pt-2">
          <button
            type="button"
            onClick={handleSignOut}
            className="w-full flex items-center justify-center gap-2 py-3 bg-white border border-gray-300 rounded-2xl text-xs font-semibold text-gray-800 hover:bg-gray-50 shadow-sm"
          >
            <LogOut className="w-4 h-4 text-gray-600" aria-hidden="true" />
            <span>Sign Out</span>
          </button>
        </div>

        {showDeleteModal && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="delete-modal-title"
            className="fixed inset-0 bg-black/40 backdrop-blur-sm z-30 flex items-center justify-center p-4"
          >
            <div className="bg-white rounded-2xl max-w-sm w-full p-5 space-y-4 shadow-xl">
              <div className="flex items-center gap-2 text-red-600">
                <AlertTriangle className="w-5 h-5" aria-hidden="true" />
                <h3 id="delete-modal-title" className="text-base font-bold text-gray-900">Delete Account?</h3>
              </div>
              <p className="text-xs text-gray-700 leading-relaxed">
                This action is permanent and irreversible. All your household members, health conditions, saved places, and exposure history will be deleted.
              </p>
              <div>
                <label htmlFor="confirm-delete-input" className="block text-xs font-medium text-gray-700 mb-1">
                  Type <span className="font-bold text-red-700">DELETE</span> to confirm:
                </label>
                <input
                  id="confirm-delete-input"
                  type="text"
                  value={deleteConfirmText}
                  onChange={(e) => setDeleteConfirmText(e.target.value)}
                  placeholder="DELETE"
                  className="w-full text-xs px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:border-red-600"
                />
              </div>
              <div className="flex gap-2 justify-end pt-2">
                <button
                  type="button"
                  onClick={() => setShowDeleteModal(false)}
                  className="px-3 py-1.5 text-xs text-gray-700 hover:text-gray-900"
                >
                  Cancel
                </button>
                <button
                  type="button"
                  onClick={handleDeleteAccount}
                  disabled={deleteConfirmText.trim().toLowerCase() !== "delete" || deleting}
                  className="px-4 py-1.5 bg-red-600 text-white text-xs font-semibold rounded-lg hover:bg-red-700 disabled:opacity-40"
                >
                  {deleting ? "Deleting..." : "Permanently Delete"}
                </button>
              </div>
            </div>
          </div>
        )}
      </main>

      <BottomNav />
    </div>
  );
}
