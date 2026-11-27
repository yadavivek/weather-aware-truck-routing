import type { Analysis, Corridor, Place, Trip } from './types'

const apiRoot = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/$/, '')
const apiBaseUrl = `${apiRoot}/api/v1/`

async function request<T>(path: string, init?: RequestInit): Promise<T> {
  console.info('Backend API base URL:', new URL(apiBaseUrl, window.location.href).href)
  const response = await fetch(`${apiBaseUrl}${path}`, init)
  const data = await response.json().catch(() => null)
  if (!response.ok || !data) {
    const error = data?.error
    const details = error?.fields ? Object.values(error.fields).flat(Infinity)
      .filter((value): value is string => typeof value === 'string').join(' ') : ''
    const fallback = response.status === 429 ? 'Request limit reached. Try again shortly.' : 'The service is unavailable. Try again.'
    throw new Error([error?.message || fallback, details].filter(Boolean).join(' '))
  }
  return data as T
}

const post = (data: object, signal?: AbortSignal): RequestInit => ({
  method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(data), signal,
})

export const api = {
  geocode: (q: string, signal: AbortSignal) =>
    request<{ results: Place[] }>(`geocode/?q=${encodeURIComponent(q)}`, { signal }),
  analyze: (trip: Trip) => request<Analysis>('routes/analyze/', post(trip)),
  corridor: (analysisId: string, signal: AbortSignal) =>
    request<Corridor>('weather/corridor/', post({ analysis_id: analysisId }, signal)),
}

export const errorText = (error: unknown) => error instanceof Error ? error.message : 'Something went wrong. Try again.'
