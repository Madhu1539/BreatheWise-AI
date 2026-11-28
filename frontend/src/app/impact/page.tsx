"use client";
import { useEffect, useState } from "react";
import { useRouter } from "next/navigation";
import { Zap, Loader2, TrendingDown, Info, AlertCircle } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import BottomNav from "@/components/ui/BottomNav";
import api, { getErrorMessage } from "@/lib/api";
import { getCurrentCoords } from "@/lib/location";

interface ImpactResult {
  outdoor_pm25?: number;
  indoor_pm25?: number;
  exposure?: { total_dose_ug?: number };
  indoor_model?: { indoor_outdoor_ratio?: number };
  emission_savings?: { pm25_saved_g_per_year?: number; reduction_pct?: number } | null;
  summary?: string;
}

const VENTILATION_OPTIONS = [
  { value: "natural", label: "Natural (Windows open)" },
  { value: "fan",     label: "Fan only" },
  { value: "mixed",   label: "Mixed (Fan + window)" },
  { value: "ac",      label: "Air Conditioning" },
];

const COMMUTE_MODES = [
  { value: "", label: "None (exposure only)" },
  { value: "car", label: "Petrol Car" },
  { value: "bike", label: "Petrol 2-Wheeler" },
  { value: "auto", label: "CNG Auto" },
  { value: "bus", label: "Bus" },
  { value: "metro", label: "Metro" },
  { value: "cycle", label: "Cycle / Walk" },
  { value: "wfh", label: "Work From Home" },
];

export default function ImpactPage() {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const [form, setForm] = useState({
    lat: 28.6139, lon: 77.2090,
    ventilation_type: "mixed",
    has_purifier: false,
    cadr_m3_per_hr: null as number | null,
    room_area_m2: 20,
    hours_outdoor: 4,
    age_group: "adult",
    commute_mode_current: "",
    commute_mode_new: "metro",
    commute_distance_km: 12,
  });
  const [result, setResult] = useState<ImpactResult | null>(null);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState("");

  useEffect(() => {
    if (!accessToken) {
      router.replace("/auth/login");
      return;
    }
    let active = true;
    void getCurrentCoords().then(({ lat, lon, isFallback }) => {
      if (active && !isFallback) {
        setForm((f) => ({ ...f, lat, lon }));
      }
    });
    return () => {
      active = false;
    };
  }, [accessToken, router]);

  async function calculate() {
    setLoading(true); setError(""); setResult(null);
    try {
      const payload: Record<string, unknown> = {
        lat: form.lat, lon: form.lon,
        ventilation_type: form.ventilation_type,
        has_purifier: form.has_purifier,
        room_area_m2: form.room_area_m2,
        hours_outdoor: form.hours_outdoor,
        age_group: form.age_group,
      };
      if (form.has_purifier && form.cadr_m3_per_hr) payload.cadr_m3_per_hr = form.cadr_m3_per_hr;
      if (form.commute_mode_current && form.commute_mode_new && form.commute_distance_km > 0) {
        payload.commute_mode_current = form.commute_mode_current;
        payload.commute_mode_new = form.commute_mode_new;
        payload.commute_distance_km = form.commute_distance_km;
      }
      const res = (await api.impact.compare(payload)) as ImpactResult;
      setResult(res);
    } catch (e: unknown) {
      setError(getErrorMessage(e, "Could not calculate impact. Try again."));
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="min-h-screen bg-gray-50 pb-20">
      <header className="bg-white border-b border-gray-200 px-4 py-3 flex items-center gap-2 sticky top-0 z-10">
        <Zap className="text-sky-600 w-5 h-5" aria-hidden="true" />
        <h1 className="font-bold text-gray-900">Impact Calculator</h1>
      </header>

      <main className="max-w-lg mx-auto px-4 pt-4 space-y-4">
        <div className="bg-sky-50 border border-sky-200 rounded-xl p-3 flex gap-2">
          <Info className="w-4 h-4 text-sky-700 flex-shrink-0 mt-0.5" aria-hidden="true" />
          <p className="text-xs text-sky-900 leading-relaxed">
            Calculate your household pollution exposure and annual commute emission savings based on deterministic environmental models.
          </p>
        </div>

        <section className="bg-white rounded-2xl border border-gray-200 shadow-sm p-5 space-y-4">
          <div>
            <label htmlFor="imp-vent" className="block text-sm font-medium text-gray-700 mb-1">Ventilation Type</label>
            <select
              id="imp-vent"
              value={form.ventilation_type}
              onChange={(e) => setForm({ ...form, ventilation_type: e.target.value })}
              className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500 bg-white"
            >
              {VENTILATION_OPTIONS.map((o) => <option key={o.value} value={o.value}>{o.label}</option>)}
            </select>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="imp-area" className="block text-sm font-medium text-gray-700 mb-1">Room Area (m²)</label>
              <input
                id="imp-area"
                type="number"
                min={5}
                max={500}
                value={form.room_area_m2}
                onChange={(e) => setForm({ ...form, room_area_m2: Number(e.target.value) })}
                className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
            <div>
              <label htmlFor="imp-hours" className="block text-sm font-medium text-gray-700 mb-1">Hours Outdoors/day</label>
              <input
                id="imp-hours"
                type="number"
                min={0}
                max={24}
                value={form.hours_outdoor}
                onChange={(e) => setForm({ ...form, hours_outdoor: Number(e.target.value) })}
                className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
          </div>

          <div className="grid grid-cols-2 gap-3">
            <div>
              <label htmlFor="imp-age" className="block text-sm font-medium text-gray-700 mb-1">Age Group</label>
              <select
                id="imp-age"
                value={form.age_group}
                onChange={(e) => setForm({ ...form, age_group: e.target.value })}
                className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500 bg-white"
              >
                {["infant", "child", "adult", "elderly"].map((a) => (
                  <option key={a} value={a}>{a.charAt(0).toUpperCase() + a.slice(1)}</option>
                ))}
              </select>
            </div>
            <div className="flex flex-col justify-center">
              <label htmlFor="imp-purifier" className="flex items-center gap-2 cursor-pointer mt-5">
                <input
                  id="imp-purifier"
                  type="checkbox"
                  checked={form.has_purifier}
                  onChange={(e) => setForm({ ...form, has_purifier: e.target.checked })}
                  className="w-4 h-4 accent-sky-600"
                />
                <span className="text-sm font-medium text-gray-700">Air Purifier</span>
              </label>
            </div>
          </div>

          {form.has_purifier && (
            <div>
              <label htmlFor="imp-cadr" className="block text-sm font-medium text-gray-700 mb-1">Purifier CADR (m³/h)</label>
              <input
                id="imp-cadr"
                type="number"
                min={50}
                max={1000}
                placeholder="e.g. 300"
                value={form.cadr_m3_per_hr ?? ""}
                onChange={(e) => setForm({ ...form, cadr_m3_per_hr: e.target.value ? Number(e.target.value) : null })}
                className="w-full px-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
              />
            </div>
          )}

          <div className="pt-2 border-t border-gray-100 space-y-3">
            <p className="text-xs font-semibold text-gray-600 uppercase tracking-wider">Sustainable Commute Comparison (Optional)</p>
            <div className="grid grid-cols-2 gap-3">
              <div>
                <label htmlFor="imp-commute-cur" className="block text-xs font-medium text-gray-700 mb-1">Current Mode</label>
                <select
                  id="imp-commute-cur"
                  value={form.commute_mode_current}
                  onChange={(e) => setForm({ ...form, commute_mode_current: e.target.value })}
                  className="w-full px-2.5 py-2 border border-gray-300 rounded-lg text-xs bg-white"
                >
                  {COMMUTE_MODES.map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select>
              </div>
              <div>
                <label htmlFor="imp-commute-new" className="block text-xs font-medium text-gray-700 mb-1">Alternative Mode</label>
                <select
                  id="imp-commute-new"
                  disabled={!form.commute_mode_current}
                  value={form.commute_mode_new}
                  onChange={(e) => setForm({ ...form, commute_mode_new: e.target.value })}
                  className="w-full px-2.5 py-2 border border-gray-300 rounded-lg text-xs bg-white disabled:opacity-50"
                >
                  {COMMUTE_MODES.filter((m) => m.value).map((m) => <option key={m.value} value={m.value}>{m.label}</option>)}
                </select>
              </div>
            </div>
            {form.commute_mode_current && (
              <div>
                <label htmlFor="imp-commute-dist" className="block text-xs font-medium text-gray-700 mb-1">One-Way Distance (km)</label>
                <input
                  id="imp-commute-dist"
                  type="number"
                  min={1}
                  max={200}
                  value={form.commute_distance_km}
                  onChange={(e) => setForm({ ...form, commute_distance_km: Number(e.target.value) })}
                  className="w-full px-3 py-2 border border-gray-300 rounded-lg text-xs"
                />
              </div>
            )}
          </div>

          <button
            type="button"
            onClick={calculate}
            disabled={loading}
            className="w-full py-3 bg-sky-600 text-white font-semibold rounded-xl hover:bg-sky-700 disabled:opacity-60 transition-colors flex items-center justify-center gap-2"
          >
            {loading && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
            {loading ? "Calculating..." : "Calculate Impact"}
          </button>
        </section>

        {error && (
          <div role="alert" className="bg-red-50 border border-red-200 rounded-xl p-3 flex items-center gap-2 text-sm text-red-800">
            <AlertCircle className="w-4 h-4 flex-shrink-0" aria-hidden="true" /> {error}
          </div>
        )}

        {result && (
          <section className="bg-white rounded-2xl border border-gray-200 shadow-sm p-5 space-y-4">
            <div className="flex items-center gap-2">
              <TrendingDown className="w-5 h-5 text-green-600" aria-hidden="true" />
              <h2 className="font-bold text-gray-900">Impact Results</h2>
            </div>

            <div className="grid grid-cols-2 gap-3">
              {[
                { label: "Outdoor PM2.5", value: result.outdoor_pm25?.toFixed(1), unit: "µg/m³" },
                { label: "Indoor PM2.5",  value: result.indoor_pm25?.toFixed(1),  unit: "µg/m³" },
                { label: "Daily Dose",    value: result.exposure?.total_dose_ug?.toFixed(1), unit: "µg" },
                { label: "I/O Ratio",     value: result.indoor_model?.indoor_outdoor_ratio?.toFixed(2), unit: "" },
              ].map((m) => (
                <div key={m.label} className="bg-green-50 border border-green-100 rounded-xl p-3">
                  <p className="text-xs text-gray-700 mb-1">{m.label}</p>
                  <p className="text-2xl font-bold text-green-800">
                    {m.value ?? "--"}<span className="text-sm font-normal text-green-700 ml-0.5">{m.unit}</span>
                  </p>
                </div>
              ))}
            </div>

            {result.emission_savings && (
              <div className="bg-sky-50 border border-sky-200 rounded-xl p-3">
                <p className="text-xs font-semibold text-sky-900 uppercase tracking-wider mb-1">Commute Emission Reduction</p>
                <p className="text-sm text-sky-900 font-medium">
                  Saves {result.emission_savings.pm25_saved_g_per_year?.toFixed(1)} g PM2.5/year ({result.emission_savings.reduction_pct}% reduction)
                </p>
              </div>
            )}

            {result.summary && (
              <div className="bg-gray-50 rounded-xl p-3">
                <p className="text-xs font-semibold text-gray-700 uppercase tracking-wider mb-1.5">Summary</p>
                <p className="text-sm text-gray-800 leading-relaxed">{result.summary}</p>
              </div>
            )}
          </section>
        )}
      </main>
      <BottomNav />
    </div>
  );
}
