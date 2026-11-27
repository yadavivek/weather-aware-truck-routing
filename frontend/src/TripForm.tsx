import { ArrowRight, CalendarDays, LocateFixed, MapPin, Search, Weight } from 'lucide-react'
import { useEffect, useId, useState, type FormEvent } from 'react'
import { api, errorText } from './api'
import type { Place, Trip } from './types'

function LocationField({ label, place, onSelect, invalid }: {
  label: string
  place: Place | null
  onSelect: (place: Place | null) => void
  invalid: boolean
}) {
  const id = useId()
  const [text, setText] = useState('')
  const [open, setOpen] = useState(false)
  const [results, setResults] = useState<Place[]>([])
  const [status, setStatus] = useState('')
  const [active, setActive] = useState(-1)
  const expanded = open && !place && text.trim().length >= 2

  useEffect(() => {
    if (!expanded) return
    const controller = new AbortController()
    const timer = setTimeout(() => {
      setStatus('Searching…')
      api.geocode(text.trim(), controller.signal).then(({ results }) => {
        if (controller.signal.aborted) return
        setResults(results)
        setStatus(results.length ? '' : 'No matching cities or postal codes.')
      }).catch((error) => {
        if (!controller.signal.aborted) setStatus(errorText(error))
      })
    }, 275)
    return () => {
      clearTimeout(timer)
      controller.abort()
    }
  }, [expanded, text])

  function choose(result: Place) {
    onSelect(result)
    setText(result.label)
    setOpen(false)
  }

  const Icon = label === 'Origin' ? LocateFixed : MapPin
  return <div className="field location-field">
    <label htmlFor={id}>{label}</label>
    <div className="input-wrap">
      <Icon size={17} aria-hidden />
      <input id={id} role="combobox" aria-autocomplete="list" aria-expanded={expanded}
        aria-controls={`${id}-list`} aria-activedescendant={expanded && results[active] ? `${id}-${active}` : undefined}
        aria-invalid={invalid} autoComplete="off" placeholder="Search city or ZIP code" value={text}
        onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
        onChange={(event) => {
          setText(event.target.value)
          setResults([])
          setStatus('')
          setActive(-1)
          setOpen(true)
          onSelect(null)
        }}
        onKeyDown={(event) => {
          if (event.key === 'Escape') setOpen(false)
          if (event.key === 'ArrowDown' || event.key === 'ArrowUp') {
            if (!results.length) return
            event.preventDefault()
            setOpen(true)
            const direction = event.key === 'ArrowDown' ? 1 : -1
            setActive((index) => index < 0 && direction < 0 ? results.length - 1 :
              (index + direction + results.length) % results.length)
          }
          if (event.key === 'Enter' && expanded && results[active]) {
            event.preventDefault()
            choose(results[active])
          }
        }} />
    </div>
    {expanded && <div className="suggestions">
      <ul id={`${id}-list`} role="listbox" aria-label={`${label} suggestions`}>
        {results.map((result, index) => <li key={result.id} id={`${id}-${index}`} role="option"
          aria-selected={index === active} onMouseDown={(event) => event.preventDefault()}
          onClick={() => choose(result)}>{result.label}</li>)}
      </ul>
      {status && <div className="search-status" role="status">{status}</div>}
    </div>}
  </div>
}

function defaultDeparture() {
  const time = new Date(Date.now() + 15 * 60_000)
  return new Date(time.getTime() - time.getTimezoneOffset() * 60_000).toISOString().slice(0, 16)
}

export function TripForm({ submit, pending }: { submit: (trip: Trip) => void; pending: boolean }) {
  const [origin, setOrigin] = useState<Place | null>(null)
  const [destination, setDestination] = useState<Place | null>(null)
  const [departure, setDeparture] = useState(defaultDeparture)
  const [weight, setWeight] = useState('35000')
  const [interval, setInterval] = useState(25)
  const [error, setError] = useState('')

  function onSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault()
    const time = new Date(departure)
    if (!origin || !destination) return setError('Select an origin and destination from the suggestions.')
    if (origin.latitude === destination.latitude && origin.longitude === destination.longitude) {
      return setError('Choose a different destination.')
    }
    if (!departure || !Number.isFinite(time.getTime()) || time.getTime() < Date.now() - 300_000 ||
      time.getTime() > Date.now() + 7 * 86_400_000) {
      return setError('Choose a departure between now and seven days from now.')
    }
    if (!weight.trim() || !Number.isFinite(Number(weight)) || Number(weight) < 0 || Number(weight) > 300000) {
      return setError('Enter a load weight from 0 to 300,000 lb.')
    }
    setError('')
    const point = ({ latitude, longitude }: Place) => ({ latitude, longitude })
    submit({ origin: point(origin), destination: point(destination), departure_time: time.toISOString(),
      load_weight_lb: Number(weight), checkpoint_interval_miles: interval })
  }

  return <form className="panel trip-form" onSubmit={onSubmit} noValidate aria-labelledby="trip-heading">
    <div className="panel-heading"><div className="icon-tile"><Search size={19} /></div><div>
      <h2 id="trip-heading">Trip details</h2><p>Set your route and departure</p>
    </div></div>
    <div className="form-fields">
      <LocationField label="Origin" place={origin} onSelect={setOrigin} invalid={Boolean(error && !origin)} />
      <LocationField label="Destination" place={destination} onSelect={setDestination} invalid={Boolean(error && !destination)} />
      <div className="field">
        <label htmlFor="departure">Departure <small>local time</small></label>
        <div className="input-wrap"><CalendarDays size={17} aria-hidden />
          <input id="departure" type="datetime-local" required value={departure} onChange={(event) => setDeparture(event.target.value)} />
        </div>
      </div>
      <div className="field">
        <label htmlFor="load">Load weight</label>
        <div className="input-wrap"><Weight size={17} aria-hidden />
          <input id="load" type="number" min="0" max="300000" required value={weight} onChange={(event) => setWeight(event.target.value)} />
          <span className="unit">lb</span>
        </div>
      </div>
      <fieldset className="field">
        <legend>Checkpoint spacing</legend>
        <div className="spacing-options">
          {[10, 25, 50].map((miles) => <label key={miles}>
            <input type="radio" name="spacing" value={miles} checked={interval === miles} onChange={() => setInterval(miles)} />
            <span>{miles} mi</span>
          </label>)}
        </div>
      </fieldset>
    </div>
    {error && <p className="error" role="alert">{error}</p>}
    <button className="primary" disabled={pending} type="submit">
      {pending ? <><span className="spinner" /> Analyzing routes…</> : <>Analyze routes <ArrowRight size={18} /></>}
    </button>
  </form>
}
