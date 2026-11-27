import '@testing-library/jest-dom/vitest'
import { act, cleanup, fireEvent, render, screen, waitFor } from '@testing-library/react'
import userEvent from '@testing-library/user-event'
import { afterEach, beforeEach, describe, expect, it, vi } from 'vitest'
import App from './App'
import { api } from './api'
import type { Analysis, Corridor, Place, RouteOption } from './types'

const map = vi.hoisted(() => ({ draws: vi.fn(), fit: vi.fn(), handlers: new Map<string, (event: object) => void>(), popup: vi.fn() }))

vi.mock('maplibre-gl', () => ({
  default: {
    Map: class {
      addControl() {}
      addSource() {}
      addLayer() {}
      remove() {}
      off() {}
      fitBounds = map.fit
      on(event: string, layer: string | (() => void), handler: (event: object) => void) {
        if (event === 'load' && typeof layer === 'function') layer()
        if (typeof layer === 'string') map.handlers.set(`${event}:${layer}`, handler)
      }
      getSource(id: string) { return { setData: (data: object) => map.draws(id, data) } }
    },
    NavigationControl: class {},
    LngLatBounds: class { extend() {} },
    Marker: class { setLngLat() { return this } addTo() { return this } remove() {} },
    Popup: class {
      setLngLat() { return this }
      setDOMContent(content: HTMLElement) { map.popup(content.textContent); return this }
      addTo() { return this }
      remove() {}
    },
  },
}))

const origin: Place = { id: '1', label: 'New York, United States', latitude: 40.7, longitude: -74 }
const destination: Place = { id: '2', label: 'Philadelphia, United States', latitude: 39.95, longitude: -75.16 }
const time = '2026-11-21T10:00:00Z'
const route: RouteOption = {
  route_id: 'route-1', distance_miles: 98, duration_minutes: 110, eta: time, average_risk: 1.2,
  low_miles: 20, moderate_miles: 68, high_miles: 10, severe_miles: 0, no_travel_miles: 0, unknown_miles: 0,
  geometry: { type: 'LineString', coordinates: [[-74, 40.7], [-75.16, 39.95]] },
  checkpoints: [{ mile: 0, coordinate: [-74, 40.7], eta: time, risk: 0, reason: 'Sustained wind',
    weather: { wind_mph: 10, rain_in_hr: 0, snow_in_hr: 0 } }],
  segments: [{ coordinates: [[-74, 40.7], [-75.16, 39.95]], risk: 2, miles: 98 }],
}
const analysis: Analysis = {
  analysis_id: 'analysis-a', recommended_route_id: 'route-1', recommendation_reason: 'Fewest Severe miles',
  routes: [route, { ...route, route_id: 'route-2', no_travel_miles: 10, unknown_miles: 3, average_risk: null }],
  alternative_notice: 'Routing returned 2 of 3 routes.', routing_notice: 'Driving routes lack commercial truck checks.',
}
const corridor: Corridor = {
  times: Array.from({ length: 49 }, (_, hour) => new Date(Date.parse(time) + hour * 3_600_000).toISOString()),
  samples: [{ coordinate: [-74, 40.7], risks: Array.from({ length: 49 }, (_, hour) => hour ? null : 3) }],
  spacing_miles: 25, offset_miles: 12,
}

async function enterTrip() {
  const user = userEvent.setup()
  await user.type(screen.getByRole('combobox', { name: 'Origin' }), 'New York')
  await screen.findByRole('option', { name: origin.label })
  await user.keyboard('{ArrowDown}{Enter}')
  await user.type(screen.getByRole('combobox', { name: 'Destination' }), 'Philadelphia')
  await user.click(await screen.findByRole('option', { name: destination.label }))
  await user.click(screen.getByRole('radio', { name: '10 mi' }))
  return user
}

beforeEach(() => {
  vi.spyOn(api, 'geocode').mockImplementation(async (q) => ({ results: [q.includes('New') ? origin : destination] }))
  vi.spyOn(api, 'corridor').mockResolvedValue(corridor)
  map.draws.mockClear()
  map.fit.mockClear()
  map.popup.mockClear()
})

afterEach(() => {
  cleanup()
  vi.restoreAllMocks()
})

describe('Trip planner', () => {
  it('keeps the forecast disabled and validates incomplete form input', async () => {
    const analyze = vi.spyOn(api, 'analyze')
    render(<App />)
    expect(await screen.findByRole('region', { name: 'Interactive route map' })).toBeInTheDocument()
    expect(screen.getByRole('slider')).toBeDisabled()
    await userEvent.click(screen.getByRole('button', { name: 'Analyze routes' }))
    expect(screen.getByRole('alert')).toHaveTextContent('Select an origin and destination')
    expect(analyze).not.toHaveBeenCalled()
  })

  it('draws ETA risks, inspects a checkpoint, and updates forecast without changing the recommendation', async () => {
    const analyze = vi.spyOn(api, 'analyze').mockResolvedValue(analysis)
    render(<App />)
    const user = await enterTrip()
    await user.click(screen.getByRole('button', { name: 'Analyze routes' }))
    expect(analyze).toHaveBeenCalledWith(expect.objectContaining({
      origin: { latitude: 40.7, longitude: -74 }, checkpoint_interval_miles: 10, load_weight_lb: 35000,
    }))
    const first = await screen.findByRole('button', { name: /Route 1/ })
    const second = screen.getByRole('button', { name: /Route 2/ })
    expect(first).toHaveAttribute('aria-pressed', 'true')
    expect(second).toHaveTextContent('No Travel')
    expect(second).toHaveTextContent('Unknown forecast')
    expect(map.fit).toHaveBeenCalled()
    expect(map.draws).toHaveBeenCalledWith('routes', expect.objectContaining({
      features: expect.arrayContaining([expect.objectContaining({ geometry: route.geometry })]),
    }))
    act(() => map.handlers.get('click:checkpoints')?.({ features: [{ properties: { index: 0 } }], lngLat: [-74, 40.7] }))
    expect(map.popup).toHaveBeenCalledWith(expect.stringContaining('Wind 10.0 mph'))
    await user.click(second)
    expect(second).toHaveAttribute('aria-pressed', 'true')
    const slider = screen.getByRole('slider')
    await waitFor(() => expect(slider).toBeEnabled())
    fireEvent.change(slider, { target: { value: '48' } })
    expect(slider).toHaveAttribute('aria-valuetext', expect.stringContaining('Plus 48 hours'))
    expect(screen.getByText(/Forecast unavailable across the corridor/)).toBeInTheDocument()
    await waitFor(() => expect(map.draws).toHaveBeenCalledWith('forecast-unknown', expect.objectContaining({
      features: expect.arrayContaining([expect.objectContaining({ properties: expect.objectContaining({ risk: null }) })]),
    })))
    expect(first).toHaveTextContent('Recommended')
    expect(first).toHaveTextContent('Fewest Severe miles')
    expect(second).toHaveAttribute('aria-pressed', 'true')
    expect(api.corridor).toHaveBeenCalledTimes(1)
    expect(analyze).toHaveBeenCalledTimes(1)
  })

  it('shows loading progress and a provider error', async () => {
    let reject: (error: Error) => void = () => {}
    vi.spyOn(api, 'analyze').mockReturnValue(new Promise((_, failure) => { reject = failure }))
    render(<App />)
    const user = await enterTrip()
    await user.click(screen.getByRole('button', { name: 'Analyze routes' }))
    expect(screen.getByText(/checking weather/)).toHaveAttribute('role', 'status')
    expect(screen.getByRole('button', { name: 'Analyzing routes…' })).toBeDisabled()
    act(() => reject(new Error('Weather rate limit reached. Try again later.')))
    expect(await screen.findByRole('alert')).toHaveTextContent('Weather rate limit reached')
    expect(screen.getByRole('button', { name: 'Analyze routes' })).toBeEnabled()
  })

  it('retries a failed corridor fetch independently of the route analysis', async () => {
    const analyze = vi.spyOn(api, 'analyze').mockResolvedValue(analysis)
    vi.mocked(api.corridor).mockRejectedValueOnce(new Error('Weather timed out.'))
    render(<App />)
    const user = await enterTrip()
    await user.click(screen.getByRole('button', { name: 'Analyze routes' }))
    expect(await screen.findByRole('alert')).toHaveTextContent('Weather timed out')
    await user.click(screen.getByRole('button', { name: 'Retry forecast' }))
    await waitFor(() => expect(screen.getByRole('slider')).toBeEnabled())
    expect(analyze).toHaveBeenCalledOnce()
    expect(api.corridor).toHaveBeenCalledTimes(2)
  })
})
