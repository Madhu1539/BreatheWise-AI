export interface GeoCoords {
  lat: number;
  lon: number;
  isFallback: boolean;
}

export const DEFAULT_COORDS: Readonly<{ lat: number; lon: number }> = {
  lat: 28.6139,
  lon: 77.209,
};

/**
 * Resolve the user's current coordinates via the browser Geolocation API,
 * falling back cleanly to DEFAULT_COORDS (New Delhi) if unavailable or denied.
 */
export function getCurrentCoords(timeoutMs = 6000): Promise<GeoCoords> {
  return new Promise((resolve) => {
    if (typeof navigator === "undefined" || !navigator.geolocation) {
      resolve({ ...DEFAULT_COORDS, isFallback: true });
      return;
    }
    navigator.geolocation.getCurrentPosition(
      (pos) =>
        resolve({
          lat: pos.coords.latitude,
          lon: pos.coords.longitude,
          isFallback: false,
        }),
      () => resolve({ ...DEFAULT_COORDS, isFallback: true }),
      { enableHighAccuracy: false, timeout: timeoutMs, maximumAge: 300000 }
    );
  });
}
