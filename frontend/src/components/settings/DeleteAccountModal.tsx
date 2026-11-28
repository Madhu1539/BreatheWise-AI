"use client";
import { useEffect, useRef } from "react";
import { AlertTriangle } from "lucide-react";

interface DeleteAccountModalProps {
  open: boolean;
  confirmText: string;
  deleting: boolean;
  onConfirmTextChange: (value: string) => void;
  onClose: () => void;
  onConfirmDelete: () => void;
}

export function DeleteAccountModal({
  open,
  confirmText,
  deleting,
  onConfirmTextChange,
  onClose,
  onConfirmDelete,
}: DeleteAccountModalProps) {
  const inputRef = useRef<HTMLInputElement>(null);
  const previousFocusRef = useRef<HTMLElement | null>(null);

  useEffect(() => {
    if (!open) return;
    previousFocusRef.current = document.activeElement as HTMLElement | null;
    const focusTimer = window.setTimeout(() => inputRef.current?.focus(), 0);
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", onKey);
    return () => {
      window.clearTimeout(focusTimer);
      window.removeEventListener("keydown", onKey);
      previousFocusRef.current?.focus?.();
    };
  }, [open, onClose]);

  if (!open) return null;

  return (
    <div
      role="dialog"
      aria-modal="true"
      aria-labelledby="delete-modal-title"
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      className="fixed inset-0 bg-black/40 backdrop-blur-sm z-30 flex items-center justify-center p-4"
    >
      <div className="bg-white rounded-2xl max-w-sm w-full p-5 space-y-4 shadow-xl">
        <div className="flex items-center gap-2 text-red-600">
          <AlertTriangle className="w-5 h-5" aria-hidden="true" />
          <h3 id="delete-modal-title" className="text-base font-bold text-gray-900">
            Delete Account?
          </h3>
        </div>
        <p className="text-xs text-gray-700 leading-relaxed">
          This action is permanent and irreversible. All your household members, health conditions, saved places, and exposure history will be deleted.
        </p>
        <div>
          <label htmlFor="confirm-delete-input" className="block text-xs font-medium text-gray-700 mb-1">
            Type <span className="font-bold text-red-700">DELETE</span> to confirm:
          </label>
          <input
            ref={inputRef}
            id="confirm-delete-input"
            type="text"
            value={confirmText}
            onChange={(e) => onConfirmTextChange(e.target.value)}
            placeholder="DELETE"
            className="w-full text-xs px-3 py-2 border border-gray-300 rounded-lg focus:outline-none focus:border-red-600"
          />
        </div>
        <div className="flex gap-2 justify-end pt-2">
          <button
            type="button"
            onClick={onClose}
            className="px-3 py-1.5 text-xs text-gray-700 hover:text-gray-900"
          >
            Cancel
          </button>
          <button
            type="button"
            onClick={onConfirmDelete}
            disabled={confirmText.trim().toLowerCase() !== "delete" || deleting}
            className="px-4 py-1.5 bg-red-600 text-white text-xs font-semibold rounded-lg hover:bg-red-700 disabled:opacity-40"
          >
            {deleting ? "Deleting..." : "Permanently Delete"}
          </button>
        </div>
      </div>
    </div>
  );
}
