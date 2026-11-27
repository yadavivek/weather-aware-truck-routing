export type Coordinate = [longitude: number, latitude: number]
export type Point = { latitude: number; longitude: number }
export type Place = Point & { id: string; label: string }
export type Risk = 0 | 1 | 2 | 3 | 4 | null

export interface Checkpoint {
  mile: number
  coordinate: Coordinate
  eta: string
  risk: Risk
  reason: string
  weather: { wind_mph: number; rain_in_hr: number; snow_in_hr: number } | null
}

export interface RouteOption {
  route_id: string
  distance_miles: number
  duration_minutes: number
  eta: string
  average_risk: number | null
  low_miles: number
  moderate_miles: number
  high_miles: number
  severe_miles: number
  no_travel_miles: number
  unknown_miles: number
  geometry: { type: 'LineString'; coordinates: Coordinate[] }
  checkpoints: Checkpoint[]
  segments: { coordinates: Coordinate[]; miles: number; risk: Risk }[]
}

export interface Analysis {
  analysis_id: string
  recommended_route_id: string
  recommendation_reason: string
  alternative_notice: string | null
  routing_notice: string
  routes: RouteOption[]
}

export interface Corridor {
  times: string[]
  spacing_miles: number
  offset_miles: number
  samples: { coordinate: Coordinate; risks: Risk[] }[]
}

export interface Trip {
  origin: Point
  destination: Point
  departure_time: string
  load_weight_lb: number
  checkpoint_interval_miles: number
}

export const riskLabels = ['Low', 'Moderate', 'High', 'Severe', 'No Travel', 'Unknown']
export const riskColors = ['#18866e', '#b68b12', '#db681c', '#d22e40', '#711733', '#63758a']
export const routeColors = ['#007e86', '#5946a8', '#285eac']
export const dateTime = (value: string) => new Intl.DateTimeFormat(undefined, {
  dateStyle: 'medium', timeStyle: 'short',
}).format(new Date(value))

export function duration(minutes: number) {
  const rounded = Math.round(minutes)
  const hours = Math.floor(rounded / 60)
  return hours ? `${hours}h ${rounded % 60}m` : `${rounded}m`
}
