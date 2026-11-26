"use client";
import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import Link from "next/link";
import { Wind, Settings, RefreshCw, Loader2, AlertTriangle, MessageCircle, Zap, Layers, Thermometer } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { useAQIStore } from "@/store/aqiStore";
import BottomNav from "@/components/ui/BottomNav";
import api from "@/lib/api";

interface AirReadingData {
  naqi: number;
  stage: number;
  stage_label: string;
  dominant_pollutant?: string;
  pollutants?: Record<string, number>;
  station_id?: string;
  station_name?: string;
  distance_km?: number | null;
  timestamp?: string;
}

interface HourlyPoint {
  hour: string;
  avg_naqi: number;
}

interface StageInfoData {
  health_advice?: string;
  mask_recommendation?: string;
}

const QUICK_TILES = [
  { href: "/plan", icon: Layers, label: "My Plan", desc: "Today action plan" },
  { href: "/ask", icon: MessageCircle, label: "Ask AI", desc: "Get personalised advice" },
  { href: "/impact", icon: Zap, label: "Impact", desc: "Compare your choices" },
  { href: "/indoor", icon: Thermometer, label: "Indoor Air", desc: "Home air quality" },
];

const AQI_STAGES = [
  { max: 50, label: "Good", color: "bg-emerald-600", text: "text-white" },
  { max: 100, label: "Satisfactory", color: "bg-green-700", text: "text-white" },
  { max: 200, label: "Moderate", color: "bg-yellow-400", text: "text-gray-900" },
  { max: 300, label: "Poor", color: "bg-orange-600", text: "text-white" },
  { max: 400, label: "Very Poor", color: "bg-red-600", text: "text-white" },
  { max: Infinity, label: "Severe", color: "bg-purple-800", text: "text-white" },
];

function getStage(naqi: number) {
  return AQI_STAGES.find((s) => naqi <= s.max) || AQI_STAGES[AQI_STAGES.length - 1];
}

export default function DashboardPage() {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const setCurrentAQI = useAQIStore((s) => s.setCurrentAQI);
  const [aqi, setAqi] = useState<AirReadingData | null>(null);
  const [stage, setStage] = useState<StageInfoData | null>(null);
  const [history, setHistory] = useState<HourlyPoint[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [loc, setLoc] = useState<{ lat: number; lon: number } | null>(null);
  const [locFallback, setLocFallback] = useState(false);

  const fetchAQI = useCallback(async (lat: number, lon: number, silent = false) => {
    if (!silent) setLoading(true); else setRefreshing(true);
    setError("");
    try {
      const aqiRes = (await api.air.current(lat, lon)) as AirReadingData;
      setAqi(aqiRes);
      setCurrentAQI(aqiRes.naqi);
      const stageRes = (await api.air.stage(aqiRes.naqi)) as StageInfoData;
      setStage(stageRes);
      if (aqiRes.station_id && /^[0-9a-f-]{36}$/i.test(aqiRes.station_id)) {
        const histRes = (await api.air.history(aqiRes.station_id, 24).catch(() => ({ data: [] }))) as { data?: HourlyPoint[] };
        setHistory(histRes.data || []);
      } else {
        setHistory([]);
      }
    } catch (e: unknown) {
      setError(e instanceof Error ? e.message : "Could not fetch AQI. Check your connection.");
    } finally {
      setLoading(false);
      setRefreshing(false);
    }
  }, [setCurrentAQI]);

  const getLocation = useCallback(() => {
    setLoading(true);
    setLocFallback(false);
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => {
          const l = { lat: pos.coords.latitude, lon: pos.coords.longitude };
          setLoc(l);
          setLocFallback(false);
          void fetchAQI(l.lat, l.lon);
        },
        () => {
          setLocFallback(true);
          void fetchAQI(28.6139, 77.2090);
        },
        { enableHighAccuracy: false, timeout: 6000, maximumAge: 300000 }
      );
    } else {
      setLocFallback(true);
      void fetchAQI(28.6139, 77.2090);
    }
  }, [fetchAQI]);

  useEffect(() => {
    if (!accessToken) {
      router.replace("/auth/login");
      return;
    }
    const id = window.setTimeout(() => getLocation(), 0);
    return () => window.clearTimeout(id);
  }, [accessToken, getLocation, router]);

  function refresh() {
    if (loc) void fetchAQI(loc.lat, loc.lon, true);
    else getLocation();
  }

  const aqiStage = aqi ? getStage(aqi.naqi) : null;

  return (
    <div className="min-h-screen bg-gray-50 pb-20">
      <header className="bg-white border-b border-gray-200 px-4 py-3 flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center gap-2">
          <Wind className="text-sky-600 w-5 h-5" aria-hidden="true" />
          <h1 className="font-bold text-gray-900">BreatheWise</h1>
        </div>
        <div className="flex items-center gap-2">
          <button
            type="button"
            aria-label="Refresh air quality data"
            onClick={refresh}
            disabled={refreshing}
            className="p-2 rounded-lg text-gray-600 hover:text-sky-600 hover:bg-sky-50 transition-colors"
          >
            <RefreshCw className={`w-4 h-4 ${refreshing ? "animate-spin" : ""}`} aria-hidden="true" />
          </button>
          <Link
            href="/settings"
            aria-label="Settings and privacy"
            className="p-2 rounded-lg text-gray-600 hover:text-gray-900 hover:bg-gray-100 transition-colors"
          >
            <Settings className="w-4 h-4" aria-hidden="true" />
          </Link>
        </div>
      </header>

      <main className="max-w-lg mx-auto px-4 pt-4 space-y-4">
        {loading ? (
          <div role="status" aria-label="Loading air quality" className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8 flex items-center justify-center">
            <Loader2 className="w-8 h-8 animate-spin text-sky-600" aria-hidden="true" />
          </div>
        ) : error ? (
          <div role="alert" className="bg-red-50 border border-red-200 rounded-2xl p-6 flex items-center justify-between gap-3">
            <div className="flex items-center gap-3">
              <AlertTriangle className="w-5 h-5 text-red-600 flex-shrink-0" aria-hidden="true" />
              <p className="text-sm text-red-800">{error}</p>
            </div>
            <button
              type="button"
              onClick={getLocation}
              className="px-3 py-1.5 bg-red-600 text-white text-xs font-semibold rounded-lg hover:bg-red-700"
            >
              Retry
            </button>
          </div>
        ) : aqi && aqiStage ? (
          <section aria-label="Current Air Quality" className={`rounded-2xl p-6 relative overflow-hidden ${aqiStage.color} ${aqiStage.text}`}>
            <div className="absolute inset-0 opacity-10" aria-hidden="true">
              <div className="absolute -right-8 -top-8 w-40 h-40 rounded-full bg-white" />
            </div>
            <div className="relative">
              <div className="flex items-start justify-between mb-4">
                <div>
                  <p className="text-sm font-medium opacity-90">Air Quality Index (NAQI)</p>
                  <p className="text-6xl font-extrabold leading-none mt-1">{aqi.naqi}</p>
                </div>
                <span className="inline-block bg-black/15 rounded-full px-3 py-1 text-sm font-semibold">
                  {aqiStage.label}
                </span>
              </div>
              {aqi.dominant_pollutant && (
                <p className="text-sm opacity-90">Dominant: <strong>{aqi.dominant_pollutant.toUpperCase()}</strong></p>
              )}
              {aqi.station_name && (
                <p className="text-xs opacity-90 mt-1 truncate">
                  Station: {aqi.station_name}{aqi.distance_km != null && aqi.distance_km > 0 ? ` (${aqi.distance_km} km away)` : ""}
                </p>
              )}
              {locFallback && (
                <p className="text-xs opacity-90 mt-0.5">Location permission unavailable — showing Delhi default</p>
              )}
              {aqi.timestamp && <p className="text-xs opacity-85 mt-0.5">Updated {new Date(aqi.timestamp).toLocaleTimeString()}</p>}
            </div>
          </section>
        ) : null}

        {stage?.health_advice && (
          <section className="bg-white rounded-2xl border border-gray-200 shadow-sm p-4">
            <h2 className="text-xs font-semibold text-gray-600 uppercase tracking-wider mb-2">Health Advisory</h2>
            <p className="text-sm text-gray-800 leading-relaxed">{stage.health_advice}</p>
          </section>
        )}

        <nav aria-label="Quick actions" className="grid grid-cols-2 gap-3">
          {QUICK_TILES.map((tile) => (
            <Link key={tile.href} href={tile.href}
              className="bg-white rounded-xl border border-gray-200 shadow-sm p-4 flex flex-col gap-2 hover:shadow-md hover:border-sky-200 transition-all group">
              <div className="w-9 h-9 rounded-lg bg-sky-50 flex items-center justify-center group-hover:bg-sky-100 transition-colors">
                <tile.icon className="w-5 h-5 text-sky-600" aria-hidden="true" />
              </div>
              <div>
                <p className="font-semibold text-gray-900 text-sm">{tile.label}</p>
                <p className="text-xs text-gray-600">{tile.desc}</p>
              </div>
            </Link>
          ))}
        </nav>

        {aqi?.pollutants && Object.keys(aqi.pollutants).length > 0 && (
          <section className="bg-white rounded-2xl border border-gray-200 shadow-sm p-4">
            <h2 className="text-xs font-semibold text-gray-600 uppercase tracking-wider mb-3">Pollutant Levels</h2>
            <div className="grid grid-cols-2 gap-2">
              {Object.entries(aqi.pollutants).map(([k, v]) => (
                <div key={k} className="bg-gray-50 rounded-lg p-2.5">
                  <p className="text-xs text-gray-600 uppercase font-medium">{k}</p>
                  <p className="text-sm font-bold text-gray-900">
                    {typeof v === "number" ? v.toFixed(1) : v} <span className="font-normal text-xs text-gray-600">µg/m³</span>
                  </p>
                </div>
              ))}
            </div>
          </section>
        )}

        {history.length > 0 && (
          <section className="bg-white rounded-2xl border border-gray-200 shadow-sm p-4">
            <h2 className="text-xs font-semibold text-gray-600 uppercase tracking-wider mb-3">24-Hour NAQI Trend</h2>
            <div className="flex items-end gap-1.5 h-20" role="list" aria-label="Hourly NAQI readings">
              {history.slice(-12).map((pt) => {
                const pct = Math.min(100, Math.max(12, Math.round((pt.avg_naqi / 500) * 100)));
                const hr = new Date(pt.hour).toLocaleTimeString([], { hour: "numeric" });
                return (
                  <div key={pt.hour} role="listitem" className="flex-1 flex flex-col items-center gap-1" title={`${hr}: NAQI ${pt.avg_naqi}`}>
                    <div className="w-full bg-sky-500 rounded-t" style={{ height: `${pct}%` }} />
                    <span className="text-[10px] text-gray-600">{hr}</span>
                  </div>
                );
              })}
            </div>
          </section>
        )}
      </main>
      <BottomNav />
    </div>
  );
}
