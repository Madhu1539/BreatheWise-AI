"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { useRouter } from "next/navigation";
import { Wind, MapPin, Users, ChevronRight, Loader2, Search, Plus, Trash2 } from "lucide-react";
import api from "@/lib/api";
import { useAuthStore } from "@/store/authStore";

type Place = { display_name: string; lat: number | string; lon: number | string };
type Member = { role: "adult" | "child" | "elderly" | "infant"; has_respiratory_condition: boolean };
const ROLES = ["adult", "child", "elderly", "infant"] as const;

export default function OnboardingPage() {
  const router = useRouter();
  const { accessToken } = useAuthStore();
  const [step, setStep] = useState(1);
  const [query, setQuery] = useState("");
  const [results, setResults] = useState<Place[]>([]);
  const [selected, setSelected] = useState<Place | null>(null);
  const [searching, setSearching] = useState(false);
  const [members, setMembers] = useState<Member[]>([{ role: "adult", has_respiratory_condition: false }]);
  const [saving, setSaving] = useState(false);
  const [error, setError] = useState("");
  const debounceRef = useRef<ReturnType<typeof setTimeout> | null>(null);

  useEffect(() => {
    if (!accessToken) {
      router.replace("/auth/login");
    }
    return () => {
      if (debounceRef.current) clearTimeout(debounceRef.current);
    };
  }, [accessToken, router]);

  const searchPlaces = useCallback(async (q: string) => {
    if (q.length < 3) { setResults([]); return; }
    setSearching(true);
    try {
      const res = await api.places.search(q);
      if (Array.isArray(res)) {
        setResults(res as Place[]);
      } else {
        setResults(((res as { results?: Place[] })?.results) || []);
      }
    } catch { setResults([]); }
    finally { setSearching(false); }
  }, []);

  function onQueryChange(v: string) {
    setQuery(v);
    if (debounceRef.current) clearTimeout(debounceRef.current);
    debounceRef.current = setTimeout(() => searchPlaces(v), 400);
  }

  function addMember() { setMembers([...members, { role: "adult", has_respiratory_condition: false }]); }
  function removeMember(i: number) { setMembers(members.filter((_, idx) => idx !== i)); }
  function updateMember(i: number, patch: Partial<Member>) {
    setMembers(members.map((m, idx) => idx === i ? { ...m, ...patch } : m));
  }

  async function finish() {
    if (!selected) { setError("Please select a location"); return; }
    setSaving(true); setError("");
    try {
      const city = selected.display_name.split(",")[0].trim().slice(0, 100);
      await api.household.update({
        city,
        lat: Number(selected.lat),
        lon: Number(selected.lon),
      });
      await api.household.replaceMembers(
        members.map((m) => ({
          age_group: m.role,
          has_respiratory_condition: m.has_respiratory_condition,
        }))
      );
      router.push("/dashboard");
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not save household. Try again.");
    } finally { setSaving(false); }
  }

  return (
    <main className="min-h-screen flex items-center justify-center bg-gradient-to-b from-sky-50 to-white px-4 py-8">
      <div className="w-full max-w-md">
        <div className="text-center mb-8">
          <div className="inline-flex items-center gap-2 mb-3">
            <Wind className="text-sky-600 w-6 h-6" aria-hidden="true" />
            <span className="font-bold text-lg text-gray-900">BreatheWise</span>
          </div>
          <div
            role="progressbar"
            aria-valuenow={step}
            aria-valuemin={1}
            aria-valuemax={2}
            aria-label={`Step ${step} of 2`}
            className="flex justify-center gap-2 mb-4"
          >
            {[1, 2].map((s) => (
              <div key={s} className={`h-2 rounded-full transition-all duration-300 ${s === step ? "w-8 bg-sky-600" : s < step ? "w-4 bg-sky-300" : "w-4 bg-gray-200"}`} />
            ))}
          </div>
          <h1 className="text-2xl font-bold text-gray-900">{step === 1 ? "Where do you live?" : "Who is in your household?"}</h1>
          <p className="text-sm text-gray-600 mt-1">{step === 1 ? "We use this to fetch real-time AQI for your area" : "We personalise guidance based on household health needs"}</p>
        </div>

        <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-6">
          {error && (
            <div role="alert" className="bg-red-50 border border-red-200 text-red-700 text-sm rounded-lg px-3 py-2 mb-4">
              {error}
            </div>
          )}

          {step === 1 && (
            <div className="space-y-3">
              <label htmlFor="city-search" className="block text-xs font-medium text-gray-700">
                Search City or Locality
              </label>
              <div className="relative">
                <Search className="absolute left-3 top-1/2 -translate-y-1/2 w-4 h-4 text-gray-500" aria-hidden="true" />
                <input
                  id="city-search"
                  type="text"
                  value={query}
                  onChange={(e) => onQueryChange(e.target.value)}
                  placeholder="Search your city or area..."
                  className="w-full pl-9 pr-3 py-2.5 border border-gray-300 rounded-lg text-sm focus:outline-none focus:ring-2 focus:ring-sky-500"
                />
                {searching && <Loader2 className="absolute right-3 top-1/2 -translate-y-1/2 w-4 h-4 animate-spin text-sky-600" aria-label="Searching locations" />}
              </div>
              {results.length > 0 && (
                <div role="listbox" aria-label="Location suggestions" className="border border-gray-200 rounded-lg overflow-hidden divide-y divide-gray-100">
                  {results.slice(0, 5).map((r, i) => (
                    <button
                      type="button"
                      role="option"
                      aria-selected={selected?.display_name === r.display_name}
                      key={i}
                      onClick={() => { setSelected(r); setResults([]); setQuery(r.display_name); }}
                      className="w-full text-left px-3 py-2.5 text-sm text-gray-700 hover:bg-sky-50 flex items-start gap-2"
                    >
                      <MapPin className="w-4 h-4 text-sky-600 mt-0.5 flex-shrink-0" aria-hidden="true" />
                      <span className="line-clamp-2">{r.display_name}</span>
                    </button>
                  ))}
                </div>
              )}
              {selected && (
                <div className="flex items-center gap-2 bg-sky-50 border border-sky-200 rounded-lg px-3 py-2 text-sm text-sky-800">
                  <MapPin className="w-4 h-4 flex-shrink-0" aria-hidden="true" />
                  <span className="line-clamp-1">{selected.display_name}</span>
                </div>
              )}
              <button
                type="button"
                onClick={() => { if (!selected) { setError("Select a location first"); return; } setError(""); setStep(2); }}
                className="w-full py-2.5 bg-sky-600 text-white font-semibold rounded-lg hover:bg-sky-700 transition-colors flex items-center justify-center gap-2"
              >
                Next <ChevronRight className="w-4 h-4" aria-hidden="true" />
              </button>
            </div>
          )}

          {step === 2 && (
            <div className="space-y-4">
              <div className="flex items-center gap-2 mb-2">
                <Users className="w-4 h-4 text-sky-600" aria-hidden="true" />
                <span className="text-sm font-medium text-gray-700">Household Members ({members.length})</span>
              </div>
              <div className="space-y-3 max-h-64 overflow-y-auto pr-1">
                {members.map((m, i) => (
                  <div key={i} className="flex items-center gap-2 p-3 bg-gray-50 rounded-lg">
                    <select
                      aria-label={`Member ${i + 1} age group`}
                      value={m.role}
                      onChange={(e) => updateMember(i, { role: e.target.value as Member["role"] })}
                      className="flex-1 text-sm border border-gray-300 rounded-md px-2 py-1.5 bg-white focus:outline-none focus:ring-1 focus:ring-sky-500"
                    >
                      {ROLES.map((r) => <option key={r} value={r}>{r.charAt(0).toUpperCase() + r.slice(1)}</option>)}
                    </select>
                    <label className="flex items-center gap-1.5 text-xs text-gray-700 whitespace-nowrap cursor-pointer">
                      <input
                        type="checkbox"
                        checked={m.has_respiratory_condition}
                        onChange={(e) => updateMember(i, { has_respiratory_condition: e.target.checked })}
                        className="rounded accent-sky-600"
                      />
                      Respiratory
                    </label>
                    {members.length > 1 && (
                      <button
                        type="button"
                        aria-label={`Remove member ${i + 1}`}
                        onClick={() => removeMember(i)}
                        className="text-gray-500 hover:text-red-600 transition-colors"
                      >
                        <Trash2 className="w-4 h-4" aria-hidden="true" />
                      </button>
                    )}
                  </div>
                ))}
              </div>
              <button
                type="button"
                onClick={addMember}
                className="w-full py-2 border border-dashed border-gray-300 rounded-lg text-sm text-gray-700 hover:border-sky-500 hover:text-sky-700 transition-colors flex items-center justify-center gap-1"
              >
                <Plus className="w-4 h-4" aria-hidden="true" /> Add Member
              </button>
              <div className="flex gap-2 pt-2">
                <button
                  type="button"
                  onClick={() => setStep(1)}
                  className="flex-1 py-2.5 border border-gray-300 text-gray-700 font-medium rounded-lg hover:bg-gray-50 transition-colors text-sm"
                >
                  Back
                </button>
                <button
                  type="button"
                  onClick={finish}
                  disabled={saving}
                  className="flex-1 py-2.5 bg-sky-600 text-white font-semibold rounded-lg hover:bg-sky-700 disabled:opacity-60 transition-colors flex items-center justify-center gap-2 text-sm"
                >
                  {saving && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
                  {saving ? "Saving..." : "Start Monitoring"}
                </button>
              </div>
            </div>
          )}
        </div>
      </div>
    </main>
  );
}
