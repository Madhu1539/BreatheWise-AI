import { create } from "zustand";

interface AQIState {
  currentAQI: number | null;
  stageLabel: string | null;
  lat: number | null;
  lon: number | null;
  setCurrentAQI: (naqi: number) => void;
  setLocation: (lat: number, lon: number) => void;
  setStageLabel: (label: string) => void;
  reset: () => void;
}

export const useAQIStore = create<AQIState>((set) => ({
  currentAQI: null,
  stageLabel: null,
  lat: null,
  lon: null,
  setCurrentAQI: (naqi) => set({ currentAQI: naqi }),
  setLocation: (lat, lon) => set({ lat, lon }),
  setStageLabel: (label) => set({ stageLabel: label }),
  reset: () => set({ currentAQI: null, stageLabel: null, lat: null, lon: null }),
}));
