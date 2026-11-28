import { AlertCircle, CloudSun, Route, ShieldAlert, Truck } from 'lucide-react'
import { lazy, Suspense, useEffect, useState } from 'react'
import { api, errorText } from './api'
import { RouteCards } from './RouteCards'
import { TripForm } from './TripForm'
import { WeatherTimeline } from './WeatherTimeline'
import type { Analysis, Corridor, Trip } from './types'
import './styles.css'

const RouteMap = lazy(() => import('./RouteMap').then(({ RouteMap }) => ({ default: RouteMap })))

export default function App() {
  const [analysis, setAnalysis] = useState<Analysis | null>(null)
  const [selected, setSelected] = useState('')
  const [pending, setPending] = useState(false)
  const [error, setError] = useState('')
  const [forecast, setForecast] = useState<Corridor | null>(null)
  const [weatherError, setWeatherError] = useState('')
  const [weatherLoading, setWeatherLoading] = useState(false)
  const [hour, setHour] = useState(0)
  const [heatmap, setHeatmap] = useState(true)
  const [attempt, setAttempt] = useState(0)
  const analysisId = analysis?.analysis_id

  useEffect(() => {
    if (!analysisId) return
    const controller = new AbortController()
    api.corridor(analysisId, controller.signal).then((data) => {
      if (!controller.signal.aborted) setForecast(data)
    }).catch((cause) => {
      if (!controller.signal.aborted) setWeatherError(errorText(cause))
    }).finally(() => {
      if (!controller.signal.aborted) setWeatherLoading(false)
    })
    return () => controller.abort()
  }, [analysisId, attempt])

  async function submit(trip: Trip) {
    if (pending) return
    setPending(true)
    setError('')
    try {
      const result = await api.analyze(trip)
      setAnalysis(result)
      setSelected(result.recommended_route_id)
      setForecast(null)
      setHour(0)
      setWeatherError('')
      setWeatherLoading(true)
    } catch (cause) {
      setError(errorText(cause))
    } finally {
      setPending(false)
    }
  }

  function retryWeather() {
    setWeatherError('')
    setWeatherLoading(true)
    setAttempt((count) => count + 1)
  }

  return <>
    <header className="topbar"><div className="topbar-inner">
      <div className="brand"><div className="brand-icon"><Truck size={23} /></div><span>Weather<span>Route</span></span></div>
      <div className="header-context"><CloudSun size={18} /> Weather-aware routing</div>
    </div></header>
    <main>
      <div className="intro"><h1>Trip planner</h1>
        <p>Compare road routes using the weather forecast at your estimated arrival times.</p></div>
      <div className="dashboard">
        <aside className="sidebar" aria-label="Trip controls and route options">
          <TripForm submit={submit} pending={pending} />
          {pending && <div className="notice" role="status">Finding routes and checking weather at each checkpoint…</div>}
          {error && <div className="analysis-error" role="alert"><AlertCircle size={18} />{error}</div>}
          {analysis ? <RouteCards analysis={analysis} selected={selected} onSelect={setSelected} /> :
            <div className="panel sidebar-empty"><Route size={20} /><div><h2>Route options</h2><p>Analysis results appear here.</p></div></div>}
          <p className="routing-notice"><ShieldAlert size={18} />{analysis?.routing_notice ||
            'Driving routes lack commercial truck clearance, weight and access checks.'}</p>
        </aside>
        <div className="content">
          <Suspense fallback={<section className="panel map-frame map-loading" role="status">Loading map…</section>}>
            <RouteMap analysis={analysis} selected={selected} onSelect={setSelected} corridor={forecast} hour={hour} heatmap={heatmap} />
          </Suspense>
          <WeatherTimeline corridor={forecast} hour={hour} setHour={setHour} enabled={heatmap}
            setEnabled={setHeatmap} loading={weatherLoading} error={weatherError} retry={retryWeather} />
        </div>
      </div>
      <footer>Forecasts by <a href="https://www.weatherapi.com/">WeatherAPI.com</a>
        <span>·</span> Place search by <a href="https://open-meteo.com/">Open-Meteo</a>
        <span>·</span> Driving routes by <a href="https://project-osrm.org/">OSRM</a>
        <span>·</span> <a href="https://www.openstreetmap.org/fixthemap">Report a map issue</a></footer>
    </main>
  </>
}
