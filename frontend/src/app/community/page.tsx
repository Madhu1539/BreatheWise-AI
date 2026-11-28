"use client";
import { useEffect, useState, useCallback, useRef } from "react";
import { Users, ThumbsUp, MapPin, Plus, Check, AlertCircle } from "lucide-react";
import BottomNav from "@/components/ui/BottomNav";
import { useRequireAuth } from "@/hooks/useRequireAuth";
import api, { getErrorMessage } from "@/lib/api";

interface CommunityAction {
  id: string;
  title: string;
  description: string;
  action_type: string;
  status: string;
  endorsements_count: number;
  has_endorsed?: boolean;
  created_at: string;
}

interface CommunityGroup {
  id: string;
  name: string;
  description: string;
  city: string;
  locality?: string;
  member_count: number;
  is_member?: boolean;
}

export default function CommunityPage() {
  const accessToken = useRequireAuth();
  const [activeTab, setActiveTab] = useState<"actions" | "groups">("actions");
  const [actions, setActions] = useState<CommunityAction[]>([]);
  const [groups, setGroups] = useState<CommunityGroup[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [showNewActionModal, setShowNewActionModal] = useState(false);
  const [newActionTitle, setNewActionTitle] = useState("");
  const [newActionDesc, setNewActionDesc] = useState("");
  const [newActionType, setNewActionType] = useState("carpool");
  const actionTitleRef = useRef<HTMLInputElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  const loadData = useCallback(async () => {
    if (!accessToken) return;
    setLoading(true);
    setError(null);
    try {
      if (activeTab === "actions") {
        const data = (await api.community.actions()) as { actions?: CommunityAction[] };
        setActions(data.actions || []);
      } else {
        const data = (await api.community.groups()) as { groups?: CommunityGroup[] };
        setGroups(data.groups || []);
      }
    } catch (err: unknown) {
      setError(getErrorMessage(err, "Failed to load community data"));
    } finally {
      setLoading(false);
    }
  }, [accessToken, activeTab]);

  useEffect(() => {
    if (!accessToken) return;
    const id = window.setTimeout(() => { void loadData(); }, 0);
    return () => window.clearTimeout(id);
  }, [accessToken, loadData]);

  useEffect(() => {
    if (!showNewActionModal) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const focusTimer = window.setTimeout(() => actionTitleRef.current?.focus(), 0);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") setShowNewActionModal(false);
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", onKey);
      previousFocusRef.current?.focus?.();
    };
  }, [showNewActionModal]);

  const handleEndorse = async (actionId: string) => {
    if (!accessToken) return;
    try {
      const updated = (await api.community.endorseAction(actionId)) as { endorsements_count?: number };
      setActions((prev) =>
        prev.map((act) =>
          act.id === actionId
            ? {
                ...act,
                endorsements_count: updated.endorsements_count ?? act.endorsements_count + 1,
                has_endorsed: true,
              }
            : act
        )
      );
    } catch {
      // ignore
    }
  };

  const handleJoinGroup = async (groupId: string) => {
    if (!accessToken) return;
    try {
      await api.community.joinGroup(groupId);
      setGroups((prev) =>
        prev.map((grp) =>
          grp.id === groupId
            ? {
                ...grp,
                member_count: grp.is_member ? Math.max(0, grp.member_count - 1) : grp.member_count + 1,
                is_member: !grp.is_member,
              }
            : grp
        )
      );
    } catch {
      // ignore
    }
  };

  const handleCreateAction = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!accessToken || !newActionTitle.trim()) return;
    setError(null);
    try {
      await api.community.createAction({
        title: newActionTitle.trim(),
        description: newActionDesc.trim(),
        action_type: newActionType,
      });
      setShowNewActionModal(false);
      setNewActionTitle("");
      setNewActionDesc("");
      void loadData();
    } catch (err: unknown) {
      setError(err instanceof Error ? err.message : "Could not create action.");
    }
  };

  return (
    <div className="min-h-screen bg-gray-50 pb-20">
      <header className="bg-white border-b border-gray-200 px-4 py-4 sticky top-0 z-10">
        <div className="max-w-lg mx-auto flex items-center justify-between">
          <div className="flex items-center gap-2">
            <Users className="w-5 h-5 text-sky-600" aria-hidden="true" />
            <h1 className="text-lg font-bold text-gray-900">Community Action</h1>
          </div>
          {activeTab === "actions" && (
            <button
              type="button"
              onClick={() => setShowNewActionModal(true)}
              className="flex items-center gap-1 bg-sky-600 text-white text-xs font-semibold px-3 py-1.5 rounded-lg hover:bg-sky-700"
            >
              <Plus className="w-3.5 h-3.5" aria-hidden="true" />
              <span>Propose</span>
            </button>
          )}
        </div>
      </header>

      <main className="max-w-lg mx-auto p-4 space-y-4">
        <div role="tablist" aria-label="Community sections" className="grid grid-cols-2 p-1 bg-gray-200/80 rounded-xl text-xs font-semibold">
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "actions"}
            onClick={() => setActiveTab("actions")}
            className={`py-2 rounded-lg transition-colors ${
              activeTab === "actions" ? "bg-white text-gray-900 shadow-sm" : "text-gray-700 hover:text-gray-900"
            }`}
          >
            Neighborhood Actions
          </button>
          <button
            type="button"
            role="tab"
            aria-selected={activeTab === "groups"}
            onClick={() => setActiveTab("groups")}
            className={`py-2 rounded-lg transition-colors ${
              activeTab === "groups" ? "bg-white text-gray-900 shadow-sm" : "text-gray-700 hover:text-gray-900"
            }`}
          >
            Local Groups
          </button>
        </div>

        {error && (
          <div role="alert" className="p-3 bg-red-50 border border-red-200 rounded-xl text-xs text-red-800 flex items-center gap-2">
            <AlertCircle className="w-4 h-4 text-red-600 shrink-0" aria-hidden="true" />
            <span>{error}</span>
          </div>
        )}

        {loading ? (
          <div role="status" className="p-8 text-center text-xs text-gray-600">Loading community entries...</div>
        ) : activeTab === "actions" ? (
          <div className="space-y-3">
            {actions.length === 0 ? (
              <div className="bg-white rounded-2xl p-6 text-center border border-gray-200">
                <p className="text-sm text-gray-700">No active community actions yet.</p>
                <p className="text-xs text-gray-600 mt-1">
                  Be the first to propose a neighborhood carpool or clean-air initiative!
                </p>
                <button
                  type="button"
                  onClick={() => setShowNewActionModal(true)}
                  className="mt-4 inline-flex items-center gap-1.5 px-4 py-2 bg-sky-600 text-white text-xs font-medium rounded-lg hover:bg-sky-700"
                >
                  <Plus className="w-4 h-4" aria-hidden="true" />
                  Propose Local Action
                </button>
              </div>
            ) : (
              actions.map((act) => (
                <article key={act.id} className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200 space-y-2">
                  <div className="flex items-start justify-between gap-2">
                    <h2 className="text-sm font-bold text-gray-900">{act.title}</h2>
                    <span className="text-[11px] font-semibold uppercase px-2 py-0.5 bg-gray-100 text-gray-700 rounded">
                      {act.action_type}
                    </span>
                  </div>
                  {act.description && <p className="text-xs text-gray-700">{act.description}</p>}
                  <div className="pt-2 flex items-center justify-between border-t border-gray-100">
                    <span className="text-xs text-gray-600">
                      {act.endorsements_count || 0} neighborhood endorsements
                    </span>
                    <button
                      type="button"
                      aria-pressed={Boolean(act.has_endorsed)}
                      onClick={() => handleEndorse(act.id)}
                      className={`flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors ${
                        act.has_endorsed
                          ? "bg-emerald-50 text-emerald-800 border border-emerald-200"
                          : "bg-gray-100 text-gray-800 hover:bg-gray-200"
                      }`}
                    >
                      <ThumbsUp className="w-3.5 h-3.5" aria-hidden="true" />
                      <span>{act.has_endorsed ? "Endorsed" : "Endorse"}</span>
                    </button>
                  </div>
                </article>
              ))
            )}
          </div>
        ) : (
          <div className="space-y-3">
            {groups.length === 0 ? (
              <div className="bg-white rounded-2xl p-6 text-center border border-gray-200">
                <p className="text-sm text-gray-700">No active local clean-air groups.</p>
                <p className="text-xs text-gray-600 mt-1">
                  Connect with neighbors in your locality to coordinate carpooling and indoor safety.
                </p>
              </div>
            ) : (
              groups.map((grp) => (
                <article key={grp.id} className="bg-white rounded-2xl p-4 shadow-sm border border-gray-200 space-y-2">
                  <div className="flex items-start justify-between">
                    <div>
                      <h2 className="text-sm font-bold text-gray-900">{grp.name}</h2>
                      <div className="flex items-center gap-1 text-xs text-gray-600 mt-0.5">
                        <MapPin className="w-3.5 h-3.5" aria-hidden="true" />
                        <span>{grp.locality ? `${grp.locality}, ` : ""}{grp.city}</span>
                      </div>
                    </div>
                    <span className="text-xs text-gray-700 font-medium">{grp.member_count} members</span>
                  </div>
                  {grp.description && <p className="text-xs text-gray-700">{grp.description}</p>}
                  <div className="pt-2 border-t border-gray-100 flex justify-end">
                    <button
                      type="button"
                      aria-pressed={Boolean(grp.is_member)}
                      onClick={() => handleJoinGroup(grp.id)}
                      className={`flex items-center gap-1 text-xs font-semibold px-3 py-1.5 rounded-lg transition-colors ${
                        grp.is_member ? "bg-gray-100 text-gray-800" : "bg-sky-600 text-white hover:bg-sky-700"
                      }`}
                    >
                      {grp.is_member ? (
                        <>
                          <Check className="w-3.5 h-3.5" aria-hidden="true" />
                          <span>Joined</span>
                        </>
                      ) : (
                        <span>Join Group</span>
                      )}
                    </button>
                  </div>
                </article>
              ))
            )}
          </div>
        )}

        {showNewActionModal && (
          <div
            role="dialog"
            aria-modal="true"
            aria-labelledby="propose-action-title"
            onClick={(e) => {
              if (e.target === e.currentTarget) setShowNewActionModal(false);
            }}
            className="fixed inset-0 bg-black/40 backdrop-blur-sm z-30 flex items-center justify-center p-4"
          >
            <div className="bg-white rounded-2xl max-w-sm w-full p-5 space-y-4 shadow-xl">
              <h2 id="propose-action-title" className="text-base font-bold text-gray-900">Propose Community Action</h2>
              <form onSubmit={handleCreateAction} className="space-y-3">
                <div>
                  <label htmlFor="comm-action-title" className="block text-xs font-medium text-gray-700 mb-1">
                    Action Title
                  </label>
                  <input
                    ref={actionTitleRef}
                    id="comm-action-title"
                    type="text"
                    required
                    minLength={5}
                    placeholder="e.g. Rohini Sector 14 Carpool Pool"
                    value={newActionTitle}
                    onChange={(e) => setNewActionTitle(e.target.value)}
                    className="w-full text-xs px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:border-sky-600"
                  />
                </div>
                <div>
                  <label htmlFor="comm-action-type" className="block text-xs font-medium text-gray-700 mb-1">
                    Action Type
                  </label>
                  <select
                    id="comm-action-type"
                    value={newActionType}
                    onChange={(e) => setNewActionType(e.target.value)}
                    className="w-full text-xs px-3 py-2 border border-gray-300 rounded-lg bg-white focus:outline-none focus:border-sky-600"
                  >
                    <option value="carpool">Carpooling & Transit</option>
                    <option value="air_purifier_sharing">Filter Sharing</option>
                    <option value="stubble_awareness">Crop-Waste Awareness</option>
                    <option value="school_timing_advocacy">School Timing Change</option>
                  </select>
                </div>
                <div>
                  <label htmlFor="comm-action-desc" className="block text-xs font-medium text-gray-700 mb-1">
                    Description
                  </label>
                  <textarea
                    id="comm-action-desc"
                    rows={3}
                    placeholder="Provide details on meeting points, schedules, or community goals..."
                    value={newActionDesc}
                    onChange={(e) => setNewActionDesc(e.target.value)}
                    className="w-full text-xs px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:border-sky-600"
                  />
                </div>
                <div className="flex gap-2 justify-end pt-2">
                  <button
                    type="button"
                    onClick={() => setShowNewActionModal(false)}
                    className="px-3 py-1.5 text-xs text-gray-700 hover:text-gray-900"
                  >
                    Cancel
                  </button>
                  <button
                    type="submit"
                    className="px-4 py-1.5 bg-sky-600 text-white text-xs font-semibold rounded-lg hover:bg-sky-700"
                  >
                    Submit
                  </button>
                </div>
              </form>
            </div>
          </div>
        )}
      </main>

      <BottomNav />
    </div>
  );
}
