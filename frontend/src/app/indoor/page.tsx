"use client";
import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { useAuthStore } from "@/store/authStore";
import BottomNav from "@/components/ui/BottomNav";
import api from "@/lib/api";
import { ShieldCheck, Wind, AlertTriangle, ArrowRight, RefreshCw, Home } from "lucide-react";

interface PurifierRec {
  recommended?: boolean;
  min_cadr_m3h?: number;
  cadr_required_cfm?: number;
  ach_target?: number;
  room_volume_m3?: number;
  note?: string;
}

interface IndoorRecResponse {
  household_id?: string;
  outdoor_pm25: number;
  indoor_pm25_est?: number;
  indoor_pm25?: number;
  infiltration_factor: number;
  purifier_recommendation?: PurifierRec;
  recommendations: Array<string | { title: string; description?: string; priority?: string }>;
}

export default function IndoorPage() {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const [roomVolume, setRoomVolume] = useState<number>(50);
  const [data, setData] = useState<IndoorRecResponse | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const fetchRecommendations = useCallback(async (vol: number) => {
    setLoading(true);
    setError(null);
    try {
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
      const { lat, lon } = await getCoords();
      const json = (await api.indoor.recommendations(lat, lon, vol)) as IndoorRecResponse;
      setData(json);
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Network error");
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!accessToken) {
      router.push("/auth/login");
      return;
    }
    const id = window.setTimeout(() => { void fetchRecommendations(roomVolume); }, 0);
    return () => window.clearTimeout(id);
  }, [accessToken, fetchRecommendations, router]); // eslint-disable-line react-hooks/exhaustive-deps

  const handleVolumeChange = (newVol: number) => {
    setRoomVolume(newVol);
    void fetchRecommendations(newVol);
  };

  return (
    <div className="min-h-screen bg-gray-50 pb-20">
      <header className="bg-white border-b border-gray-200 px-4 py-4 sticky top-0 z-10">
        <div className="max-w-lg mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Home className="w-5 h-5 text-sky-600" aria-hidden="true" />
            <h1 className="text-lg font-bold text-gray-900">Indoor Air Quality</h1>
          </div>
          <button
            type="button"
            aria-label="Refresh indoor air recommendations"
            onClick={() => fetchRecommendations(roomVolume)}
            disabled={loading}
            className="p-1.5 text-gray-600 hover:text-gray-900 disabled:opacity-50"
          >
            <RefreshCw className={`w-4 h-4 ${loading ? "animate-spin" : ""}`} aria-hidden="true" />
          </button>
        </div>
      </header>

      <main className="max-w-lg mx-auto p-4 space-y-4">
        <div className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200">
          <label htmlFor="room-volume-slider" className="block text-xs font-semibold text-gray-700 uppercase tracking-wider mb-2">
            Room Size (Volume in m³)
          </label>
          <div className="flex items-center gap-3">
            <input
              id="room-volume-slider"
              type="range"
              min="20"
              max="200"
              step="5"
              value={roomVolume}
              onChange={(e) => handleVolumeChange(Number(e.target.value))}
              className="flex-1 accent-sky-600"
            />
            <span className="text-sm font-bold text-gray-800 min-w-14 text-right">
              {roomVolume} m³
            </span>
          </div>
          <p className="text-xs text-gray-600 mt-1">
            Approx. {Math.round(roomVolume / 2.7)} m² ({(Math.round(roomVolume / 2.7) * 10.76).toFixed(0)} sq ft) with standard ceiling
          </p>
        </div>

        {error && (
          <div role="alert" className="p-3 bg-red-50 border border-red-200 rounded-xl text-xs text-red-800 flex items-start gap-2">
            <AlertTriangle className="w-4 h-4 text-red-600 shrink-0 mt-0.5" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {data && (
          <div className="grid grid-cols-2 gap-3">
            <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-sm">
              <span className="text-xs font-medium text-gray-600">Outdoor PM2.5</span>
              <p className="text-2xl font-black text-gray-900 mt-1">
                {Math.round(data.outdoor_pm25 || 0)} <span className="text-xs font-normal text-gray-600">µg/m³</span>
              </p>
              <div className="text-xs text-gray-600 mt-1 flex items-center gap-1">
                <Wind className="w-3.5 h-3.5 text-gray-500" aria-hidden="true" />
                <span>Ambient baseline</span>
              </div>
            </div>

            <div className="bg-white p-4 rounded-2xl border border-gray-200 shadow-sm">
              <span className="text-xs font-medium text-gray-600">Est. Indoor PM2.5</span>
              <p className="text-2xl font-black text-sky-700 mt-1">
                {Math.round(data.indoor_pm25 ?? data.indoor_pm25_est ?? 0)} <span className="text-xs font-normal text-gray-600">µg/m³</span>
              </p>
              <div className="text-xs text-emerald-700 mt-1 flex items-center gap-1">
                <ShieldCheck className="w-3.5 h-3.5 text-emerald-600" aria-hidden="true" />
                <span>Infiltration: {((data.infiltration_factor || 0.5) * 100).toFixed(0)}%</span>
              </div>
            </div>
          </div>
        )}

        {data?.purifier_recommendation && (
          <section className="bg-gradient-to-br from-sky-50 to-indigo-50 border border-sky-200 rounded-2xl p-4 shadow-sm">
            <div className="flex items-start justify-between gap-2">
              <div>
                <h2 className="text-sm font-bold text-sky-950">Air Purifier Sizing</h2>
                <p className="text-xs text-sky-800 mt-0.5">
                  Target: {data.purifier_recommendation.ach_target} Air Changes / Hr
                </p>
              </div>
              <span className="px-2.5 py-1 bg-sky-200 text-sky-950 text-xs font-semibold rounded-full">
                CADR: {Math.round(data.purifier_recommendation.min_cadr_m3h ?? data.purifier_recommendation.cadr_required_cfm ?? 0)} m³/h
              </span>
            </div>
            <p className="text-xs text-sky-900 mt-2 leading-relaxed">
              For a {roomVolume} m³ room during moderate-to-severe outdoor pollution, a purifier rated at minimum{" "}
              <strong>{Math.round(data.purifier_recommendation.min_cadr_m3h ?? 0)} m³/h CADR</strong> delivers adequate protection.
            </p>
          </section>
        )}

        {data && data.recommendations && data.recommendations.length > 0 && (
          <section className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200">
            <h2 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-3">
              Recommended Protective Actions
            </h2>
            <ul className="space-y-2.5">
              {data.recommendations.map((rec, i) => (
                <li key={i} className="flex items-start gap-2.5 text-sm text-gray-800">
                  <ArrowRight className="w-4 h-4 text-sky-600 shrink-0 mt-0.5" aria-hidden="true" />
                  <span>{typeof rec === "string" ? rec : rec.title + (rec.description ? ` — ${rec.description}` : "")}</span>
                </li>
              ))}
            </ul>
          </section>
        )}

        <section className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200">
          <h2 className="text-xs font-bold text-gray-700 uppercase tracking-wider mb-2">
            Low-Cost Indoor Protection
          </h2>
          <ul className="text-xs text-gray-700 space-y-1.5 list-disc list-inside">
            <li>Keep windows and exterior doors shut tightly during peak pollution hours (6 AM - 10 AM).</li>
            <li>Wet-mop floors instead of dry sweeping to prevent re-suspending settled particulate matter.</li>
            <li>Avoid incense, mosquito coils, and frying foods with open lids without adequate range hood ventilation.</li>
            <li>Ensure weather stripping along door bases to lower infiltration below 35%.</li>
          </ul>
        </section>
      </main>

      <BottomNav />
    </div>
  );
}
