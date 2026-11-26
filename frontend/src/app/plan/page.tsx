"use client";
import { useEffect, useState, useCallback } from "react";
import { useRouter } from "next/navigation";
import { Layers, RefreshCw, Loader2, ChevronRight, CheckCircle2, Clock, AlertCircle } from "lucide-react";
import { useAuthStore } from "@/store/authStore";
import { useAQIStore } from "@/store/aqiStore";
import BottomNav from "@/components/ui/BottomNav";
import api from "@/lib/api";

interface PlanActionItem {
  id: string;
  action_code?: string;
  title?: string;
  description?: string;
  priority?: string;
  time_of_day?: string;
}

interface DailyPlan {
  id: string;
  title?: string;
  summary?: string;
  created_at?: string;
  naqi_at_generation?: number;
  actions?: PlanActionItem[];
  action_items?: PlanActionItem[];
}

const PRIORITY_STYLES: Record<string, { badge: string }> = {
  URGENT: { badge: "bg-red-50 text-red-800 border border-red-200" },
  HIGH:   { badge: "bg-orange-50 text-orange-800 border border-orange-200" },
  MEDIUM: { badge: "bg-yellow-50 text-yellow-800 border border-yellow-200" },
  LOW:    { badge: "bg-green-50 text-green-800 border border-green-200" },
};

export default function PlanPage() {
  const router = useRouter();
  const accessToken = useAuthStore((s) => s.accessToken);
  const currentAQI = useAQIStore((s) => s.currentAQI);
  const [plan, setPlan] = useState<DailyPlan | null>(null);
  const [loading, setLoading] = useState(true);
  const [generating, setGenerating] = useState(false);
  const [error, setError] = useState("");
  const [completed, setCompleted] = useState<Set<string>>(new Set());

  const loadPlan = useCallback(async () => {
    setLoading(true); setError("");
    try {
      const res = (await api.plans.current()) as DailyPlan;
      setPlan(res);
    } catch {
      /* no plan yet */
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    if (!accessToken) { router.replace("/auth/login"); return; }
    const id = window.setTimeout(() => { void loadPlan(); }, 0);
    return () => window.clearTimeout(id);
  }, [accessToken, loadPlan, router]);

  async function generatePlan() {
    setGenerating(true); setError("");
    const doGenerate = async (lat: number, lon: number) => {
      try {
        const res = (await api.plans.generate(lat, lon)) as DailyPlan;
        setPlan(res);
      } catch (e: unknown) {
        setError(e instanceof Error ? e.message : "Could not generate plan.");
      } finally {
        setGenerating(false);
      }
    };
    if (navigator.geolocation) {
      navigator.geolocation.getCurrentPosition(
        (pos) => { void doGenerate(pos.coords.latitude, pos.coords.longitude); },
        () => { void doGenerate(28.6139, 77.2090); },
        { enableHighAccuracy: false, timeout: 6000, maximumAge: 300000 }
      );
    } else {
      void doGenerate(28.6139, 77.2090);
    }
  }

  function toggleComplete(id: string) {
    setCompleted((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id);
      else next.add(id);
      return next;
    });
  }

  const actions = plan?.actions || plan?.action_items || [];

  return (
    <div className="min-h-screen bg-gray-50 pb-20">
      <header className="bg-white border-b border-gray-200 px-4 py-3 flex items-center justify-between sticky top-0 z-10">
        <div className="flex items-center gap-2">
          <Layers className="text-sky-600 w-5 h-5" aria-hidden="true" />
          <h1 className="font-bold text-gray-900">My Plan</h1>
        </div>
        <button
          type="button"
          onClick={generatePlan}
          disabled={generating}
          className="flex items-center gap-1.5 px-3 py-1.5 bg-sky-600 text-white text-xs font-semibold rounded-lg hover:bg-sky-700 disabled:opacity-60 transition-colors"
        >
          {generating ? <Loader2 className="w-3 h-3 animate-spin" aria-hidden="true" /> : <RefreshCw className="w-3 h-3" aria-hidden="true" />}
          {generating ? "Generating..." : "New Plan"}
        </button>
      </header>

      <main className="max-w-lg mx-auto px-4 pt-4 space-y-4">
        {error && (
          <div role="alert" className="bg-red-50 border border-red-200 rounded-xl p-3 flex items-center gap-2 text-sm text-red-800">
            <AlertCircle className="w-4 h-4 flex-shrink-0" aria-hidden="true" /> {error}
          </div>
        )}
        {loading ? (
          <div role="status" aria-label="Loading daily plan" className="flex items-center justify-center py-20">
            <Loader2 className="w-8 h-8 animate-spin text-sky-600" aria-hidden="true" />
          </div>
        ) : !plan ? (
          <div className="bg-white rounded-2xl border border-gray-200 shadow-sm p-8 text-center">
            <Layers className="w-12 h-12 text-gray-400 mx-auto mb-4" aria-hidden="true" />
            <h2 className="font-semibold text-gray-900 mb-2">No plan yet</h2>
            <p className="text-sm text-gray-600 mb-6">Generate your personalised daily action plan based on today&apos;s AQI.</p>
            <button
              type="button"
              onClick={generatePlan}
              disabled={generating}
              className="px-6 py-2.5 bg-sky-600 text-white font-semibold rounded-lg hover:bg-sky-700 disabled:opacity-60 transition-colors inline-flex items-center gap-2"
            >
              {generating && <Loader2 className="w-4 h-4 animate-spin" aria-hidden="true" />}
              Generate My Plan
            </button>
          </div>
        ) : (
          <>
            <section className="bg-white rounded-2xl border border-gray-200 shadow-sm p-4">
              <div className="flex items-start justify-between mb-2">
                <div>
                  <h2 className="font-bold text-gray-900">{plan.title || "Today's Action Plan"}</h2>
                  {plan.created_at && (
                    <p className="text-xs text-gray-600 flex items-center gap-1 mt-0.5">
                      <Clock className="w-3 h-3" aria-hidden="true" /> Generated {new Date(plan.created_at).toLocaleDateString()}
                    </p>
                  )}
                </div>
                <div className="bg-sky-50 border border-sky-200 rounded-lg px-2 py-1 text-xs font-semibold text-sky-800">
                  NAQI {plan.naqi_at_generation ?? currentAQI ?? "--"}
                </div>
              </div>
              {plan.summary && <p className="text-sm text-gray-700 mt-2 leading-relaxed">{plan.summary}</p>}
            </section>

            <div className="space-y-3">
              {actions.map((action, i) => {
                const id = action.id || String(i);
                const done = completed.has(id);
                const prio = action.priority || "MEDIUM";
                const style = PRIORITY_STYLES[prio] || PRIORITY_STYLES.MEDIUM;
                return (
                  <button
                    type="button"
                    key={id}
                    aria-pressed={done}
                    onClick={() => toggleComplete(id)}
                    className={`w-full bg-white rounded-xl border shadow-sm p-4 flex items-start gap-3 text-left transition-all hover:shadow-md ${done ? "opacity-70 border-gray-200" : "border-gray-200"}`}
                  >
                    <div className={`mt-0.5 flex-shrink-0 w-5 h-5 rounded-full border-2 flex items-center justify-center ${done ? "bg-sky-600 border-sky-600" : "border-gray-400"}`}>
                      {done && <CheckCircle2 className="w-3 h-3 text-white" aria-hidden="true" />}
                    </div>
                    <div className="flex-1 min-w-0">
                      <div className="flex items-center gap-2 mb-1 flex-wrap">
                        <p className={`text-sm font-semibold text-gray-900 ${done ? "line-through text-gray-500" : ""}`}>
                          {action.title || action.action_code}
                        </p>
                        <span className={`text-xs font-medium px-2 py-0.5 rounded-full ${style.badge}`}>{prio}</span>
                      </div>
                      {action.description && <p className="text-xs text-gray-600 leading-relaxed">{action.description}</p>}
                      {action.time_of_day && (
                        <p className="text-xs text-sky-700 mt-1 flex items-center gap-1">
                          <Clock className="w-3 h-3" aria-hidden="true" /> {action.time_of_day}
                        </p>
                      )}
                    </div>
                    <ChevronRight className="w-4 h-4 text-gray-400 flex-shrink-0 mt-0.5" aria-hidden="true" />
                  </button>
                );
              })}
            </div>

            {actions.length > 0 && (
              <section className="bg-white rounded-xl border border-gray-200 shadow-sm p-4">
                <div className="flex justify-between text-sm mb-2">
                  <span className="text-gray-700">Progress</span>
                  <span className="font-semibold text-sky-700">{completed.size}/{actions.length} completed</span>
                </div>
                <div className="w-full bg-gray-200 rounded-full h-2" role="progressbar" aria-valuenow={completed.size} aria-valuemin={0} aria-valuemax={actions.length}>
                  <div className="bg-sky-600 h-2 rounded-full transition-all duration-500"
                    style={{ width: `${(completed.size / actions.length) * 100}%` }} />
                </div>
              </section>
            )}
          </>
        )}
      </main>
      <BottomNav />
    </div>
  );
}
