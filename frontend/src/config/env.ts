/** Router basename — matches Vite `base` (no trailing slash). */
export function getBasename(): string {
  return import.meta.env.BASE_URL.replace(/\/$/, '')
}

/** Backend API origin; empty string = same-origin (dev proxy). */
export function getApiBaseUrl(): string {
  const raw = import.meta.env.VITE_API_URL?.trim() ?? ''
  return raw.replace(/\/$/, '')
}

export function isDemoModeForced(): boolean {
  return import.meta.env.VITE_DEMO_MODE === 'true'
}
