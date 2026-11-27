import { MapPin, MapPinned } from 'lucide-react'
import maplibregl, { type GeoJSONSource, type StyleSpecification } from 'maplibre-gl'
import type { FeatureCollection, LineString, Point } from 'geojson'
import { useEffect, useRef, useState } from 'react'
import { dateTime, riskColors, riskLabels, routeColors, type Analysis, type Checkpoint, type Corridor } from './types'
import { RiskLegend } from './WeatherTimeline'
import 'maplibre-gl/dist/maplibre-gl.css'

const raster: StyleSpecification = {
  version: 8,
  sources: {
    base: {
      type: 'raster',
      tiles: [import.meta.env.VITE_TILE_URL || 'https://tile.openstreetmap.org/{z}/{x}/{y}.png'],
      tileSize: 256,
      maxzoom: 19,
      attribution: import.meta.env.VITE_TILE_ATTRIBUTION ||
        '© <a href="https://www.openstreetmap.org/copyright">OpenStreetMap contributors</a>',
    },
  },
  layers: [
    { id: 'background', type: 'background', paint: { 'background-color': '#e9f0ef' } },
    { id: 'base', type: 'raster', source: 'base', paint: { 'raster-saturation': -0.55, 'raster-opacity': 0.85 } },
  ],
}

const empty: FeatureCollection = { type: 'FeatureCollection', features: [] }

function configure(map: maplibregl.Map) {
  for (const id of ['forecast', 'forecast-unknown', 'routes', 'segments', 'checkpoints']) {
    map.addSource(id, { type: 'geojson', data: empty })
  }
  map.addLayer({
    id: 'forecast', source: 'forecast', type: 'circle',
    paint: {
      'circle-radius': ['interpolate', ['exponential', 2], ['zoom'], 3, 3, 6, 10, 9, 50, 13, 145],
      'circle-color': ['get', 'color'], 'circle-color-transition': { duration: 220 },
      'circle-blur': 0.78, 'circle-opacity': 0.53,
    },
    layout: { 'circle-sort-key': ['get', 'risk'] },
  })
  map.addLayer({
    id: 'forecast-unknown', source: 'forecast-unknown', type: 'circle',
    paint: { 'circle-radius': 3, 'circle-color': riskColors[5], 'circle-opacity': 0.65 },
  })
  map.addLayer({
    id: 'route-casing', source: 'routes', type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': '#fff', 'line-width': ['case', ['get', 'selected'], 11, 6], 'line-opacity': 0.92 },
  })
  map.addLayer({
    id: 'routes', source: 'routes', type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': ['get', 'color'], 'line-width': ['case', ['get', 'selected'], 7, 4], 'line-opacity': 0.94 },
  })
  map.addLayer({
    id: 'segments', source: 'segments', type: 'line', layout: { 'line-cap': 'round', 'line-join': 'round' },
    paint: { 'line-color': ['get', 'color'], 'line-width': 3.5 },
  })
  map.addLayer({
    id: 'checkpoints', source: 'checkpoints', type: 'circle',
    paint: { 'circle-radius': 6, 'circle-color': ['get', 'color'], 'circle-stroke-width': 2, 'circle-stroke-color': '#fff' },
  })
}

function popupContent(checkpoint: Checkpoint) {
  const content = document.createElement('div')
  content.className = 'checkpoint-popup'
  const title = document.createElement('strong')
  title.textContent = `${riskLabels[checkpoint.risk ?? 5]} · Mile ${checkpoint.mile.toFixed(1)}`
  content.append(title)
  const descriptions = [`ETA ${dateTime(checkpoint.eta)}`, checkpoint.reason]
  if (checkpoint.weather) {
    const { wind_mph, rain_in_hr, snow_in_hr } = checkpoint.weather
    descriptions.push(`Wind ${wind_mph.toFixed(1)} mph · Rain ${rain_in_hr.toFixed(2)} in/hr · Snow ${snow_in_hr.toFixed(2)} in/hr`)
  }
  for (const description of descriptions) {
    const line = document.createElement('p')
    line.textContent = description
    content.append(line)
  }
  return content
}

export function forecastFeatures(corridor: Corridor | null, hour: number): [FeatureCollection<Point>, FeatureCollection<Point>] {
  const known: FeatureCollection<Point> = { type: 'FeatureCollection', features: [] }
  const unknown: FeatureCollection<Point> = { type: 'FeatureCollection', features: [] }
  for (const sample of corridor?.samples || []) {
    const risk = sample.risks[hour]
    const collection = risk == null ? unknown : known
    collection.features.push({
      type: 'Feature', geometry: { type: 'Point', coordinates: sample.coordinate },
      properties: { risk, color: riskColors[risk ?? 5] },
    })
  }
  return [known, unknown]
}

export function RouteMap({ analysis, selected, corridor, hour, heatmap, onSelect }: {
  analysis: Analysis | null
  selected: string
  corridor: Corridor | null
  hour: number
  heatmap: boolean
  onSelect: (id: string) => void
}) {
  const container = useRef<HTMLDivElement>(null)
  const map = useRef<maplibregl.Map | null>(null)
  const popup = useRef<maplibregl.Popup | null>(null)
  const [ready, setReady] = useState(false)
  const [unavailable, setUnavailable] = useState(false)

  useEffect(() => {
    if (!container.current) return
    let instance: maplibregl.Map
    try {
      instance = new maplibregl.Map({
        container: container.current, style: raster, center: [-97.5, 39], zoom: 3.2,
        attributionControl: { compact: false }, cooperativeGestures: true,
      })
    } catch {
      setUnavailable(true)
      return
    }
    map.current = instance
    instance.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'top-right')
    instance.on('load', () => {
      configure(instance)
      setReady(true)
    })
    return () => {
      popup.current?.remove()
      instance.remove()
      map.current = null
    }
  }, [])

  useEffect(() => {
    const instance = map.current
    if (!ready || !instance || !analysis) return
    const bounds = new maplibregl.LngLatBounds()
    const reference = analysis.routes[0].geometry.coordinates[0][0]
    for (const route of analysis.routes) {
      for (const [longitude, latitude] of route.geometry.coordinates) {
        const adjusted = reference + ((longitude - reference + 540) % 360) - 180
        bounds.extend([adjusted, latitude])
      }
    }
    instance.fitBounds(bounds, { padding: 65, maxZoom: 13, duration: 700 })
    const points = analysis.routes[0].checkpoints
    const markers = [[points[0], 'A', 'Origin'], [points[points.length - 1], 'B', 'Destination']].map(([point, letter, label]) => {
      const node = document.createElement('div')
      node.className = 'endpoint'
      node.textContent = String(letter)
      node.title = String(label)
      return new maplibregl.Marker({ element: node, offset: [0, -20] })
        .setLngLat((point as Checkpoint).coordinate).addTo(instance)
    })
    return () => markers.forEach((marker) => marker.remove())
  }, [analysis, ready])

  useEffect(() => {
    const instance = map.current
    if (!ready || !instance) return
    const draw = (id: string, data: FeatureCollection) => (instance.getSource(id) as GeoJSONSource).setData(data)
    const routes = analysis?.routes || []
    const active = routes.find((route) => route.route_id === selected)
    const features: FeatureCollection<LineString> = {
      type: 'FeatureCollection',
      features: routes.map((route, index) => ({
        type: 'Feature' as const, geometry: route.geometry,
        properties: { id: route.route_id, color: routeColors[index], selected: route === active },
      })).sort((a, b) => Number(a.properties.selected) - Number(b.properties.selected)),
    }
    draw('routes', features)
    draw('segments', { type: 'FeatureCollection', features: (active?.segments || []).map((segment) => ({
      type: 'Feature', geometry: { type: 'LineString', coordinates: segment.coordinates },
      properties: { color: riskColors[segment.risk ?? 5] },
    })) })
    draw('checkpoints', { type: 'FeatureCollection', features: (active?.checkpoints || []).map((checkpoint, index) => ({
      type: 'Feature', geometry: { type: 'Point', coordinates: checkpoint.coordinate },
      properties: { index, color: riskColors[checkpoint.risk ?? 5] },
    })) })
    function inspect(event: maplibregl.MapLayerMouseEvent) {
      const checkpoint = active?.checkpoints[event.features?.[0]?.properties?.index]
      if (!instance || !checkpoint) return
      popup.current?.remove()
      popup.current = new maplibregl.Popup({ maxWidth: '285px' })
        .setLngLat(event.lngLat).setDOMContent(popupContent(checkpoint)).addTo(instance)
    }
    function selectRoute(event: maplibregl.MapLayerMouseEvent) {
      const id = event.features?.[0]?.properties?.id
      if (id && !instance?.queryRenderedFeatures(event.point, { layers: ['checkpoints'] }).length) onSelect(id)
    }
    function enter() { if (instance) instance.getCanvas().style.cursor = 'pointer' }
    function leave() { if (instance) instance.getCanvas().style.cursor = '' }
    instance.on('click', 'checkpoints', inspect)
    instance.on('click', 'routes', selectRoute)
    instance.on('mouseenter', 'checkpoints', enter)
    instance.on('mouseleave', 'checkpoints', leave)
    return () => {
      popup.current?.remove()
      instance.off('click', 'checkpoints', inspect)
      instance.off('click', 'routes', selectRoute)
      instance.off('mouseenter', 'checkpoints', enter)
      instance.off('mouseleave', 'checkpoints', leave)
    }
  }, [analysis, selected, ready, onSelect])

  useEffect(() => {
    const instance = map.current
    if (!ready || !instance) return
    const frame = requestAnimationFrame(() => {
      const [known, unknown] = forecastFeatures(heatmap ? corridor : null, hour)
      const knownSource = instance.getSource<GeoJSONSource>('forecast')
      const unknownSource = instance.getSource<GeoJSONSource>('forecast-unknown')
      knownSource?.setData(known)
      unknownSource?.setData(unknown)
    })
    return () => cancelAnimationFrame(frame)
  }, [corridor, heatmap, hour, ready])

  return <section className="panel map-panel" aria-labelledby="map-heading">
    <div className="panel-heading"><div className="icon-tile"><MapPinned size={21} /></div>
      <div><h2 id="map-heading">Route map</h2><p>{analysis ? 'Select a checkpoint to inspect its forecast' : 'Compare route conditions at each checkpoint'}</p></div>
    </div>
    <div className="map-frame">
      <div className="map-canvas" ref={container} role="region" aria-label="Interactive route map" />
      {unavailable ? <div className="map-message"><MapPin size={19} /><span>The interactive map requires WebGL.</span></div> :
        !analysis && <div className="map-message"><MapPin size={19} /><span>Enter a trip to see routes on the map</span></div>}
    </div>
    <div className="map-legend"><strong>Checkpoint risk</strong><RiskLegend /></div>
  </section>
}
