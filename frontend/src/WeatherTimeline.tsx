import { CloudSun, RefreshCw } from 'lucide-react'
import { dateTime, riskColors, riskLabels, type Corridor } from './types'

export function RiskLegend({ forecast = false }: { forecast?: boolean }) {
  return <ul className="legend" aria-label={forecast ? 'Forecast risk legend' : 'Checkpoint risk legend'}>
    {riskLabels.map((label, index) => <li key={label}><i style={{ background: riskColors[index] }} />{label}</li>)}
  </ul>
}

export function WeatherTimeline({ corridor, hour, setHour, enabled, setEnabled, loading, error, retry }: {
  corridor: Corridor | null
  hour: number
  setHour: (hour: number) => void
  enabled: boolean
  setEnabled: (enabled: boolean) => void
  loading: boolean
  error: string
  retry: () => void
}) {
  const known = corridor?.samples.some((sample) => sample.risks[hour] != null)
  return <section className="panel timeline" aria-labelledby="timeline-heading">
    <div className="panel-heading">
      <div className="icon-tile"><CloudSun size={21} /></div>
      <div><h2 id="timeline-heading">Weather outlook</h2><p>48-hour corridor forecast</p></div>
      <label className="layer-toggle"><input type="checkbox" checked={enabled} onChange={(event) => setEnabled(event.target.checked)} disabled={!corridor} /> Show heatmap</label>
    </div>
    <div className="timeline-body">
      <div className="timeline-caption"><label htmlFor="forecast-hour">Forecast time</label>
        <output htmlFor="forecast-hour">{corridor ? dateTime(corridor.times[hour]) : 'Awaiting trip analysis'}</output></div>
      <input id="forecast-hour" className="range" type="range" min="0" max="48" value={hour}
        aria-valuetext={corridor ? `Plus ${hour} hours, ${dateTime(corridor.times[hour])}` : undefined}
        disabled={!corridor} onChange={(event) => setHour(Number(event.target.value))} />
      <div className="ticks" aria-hidden><span>Now</span><span>+12h</span><span>+24h</span><span>+36h</span><span>+48h</span></div>
      <RiskLegend forecast />
      {loading && <p className="quiet" role="status">Loading hourly corridor forecasts…</p>}
      {error && <div className="retry"><p className="error" role="alert">{error}</p>
        <button type="button" onClick={retry}><RefreshCw size={15} /> Retry forecast</button></div>}
      {corridor && <p className="quiet">{known ? `Samples every ~${corridor.spacing_miles} mi along the routes, with ${corridor.offset_miles} mi offsets. Colors blend between samples.` :
        'Forecast unavailable across the corridor for this hour.'} Route recommendations use checkpoint arrival times.</p>}
    </div>
  </section>
}
