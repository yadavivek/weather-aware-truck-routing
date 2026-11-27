import { AlertTriangle, Clock3, Navigation, Route as RouteIcon } from 'lucide-react'
import { dateTime, duration, routeColors, type Analysis } from './types'

export function RouteCards({ analysis, selected, onSelect }: {
  analysis: Analysis
  selected: string
  onSelect: (id: string) => void
}) {
  return <section className="panel route-panel" aria-labelledby="routes-heading">
    <div className="panel-heading"><div className="icon-tile"><RouteIcon size={19} /></div><div>
      <h2 id="routes-heading">Route options</h2><p>{analysis.routes.length} alternatives and their ETA-based weather</p>
    </div></div>
    {analysis.alternative_notice && <p className="notice">{analysis.alternative_notice}</p>}
    <div className="route-list">
      {analysis.routes.map((route, index) => {
        const recommended = route.route_id === analysis.recommended_route_id
        return <button className="route-card" type="button" key={route.route_id}
          aria-pressed={selected === route.route_id} onClick={() => onSelect(route.route_id)}>
          <span className="route-name"><i style={{ background: routeColors[index] }} /> Route {index + 1}
            {recommended && <span className="recommendation">{route.no_travel_miles ? 'First in ranking' : 'Recommended'}</span>}
          </span>
          <span className="route-metrics"><span><Navigation size={14} />{route.distance_miles.toFixed(1)} mi</span>
            <span><Clock3 size={14} />{duration(route.duration_minutes)}</span></span>
          <span className="route-eta">Arrives {dateTime(route.eta)}</span>
          <span className="route-risks">
            <span>Severe <strong>{route.severe_miles.toFixed(1)} mi</strong></span>
            <span>High <strong>{route.high_miles.toFixed(1)} mi</strong></span>
            <span>Avg risk <strong>{route.average_risk === null ? 'Unknown' : route.average_risk.toFixed(2)}</strong></span>
          </span>
          {route.no_travel_miles > 0 && <span className="flag"><AlertTriangle size={15} /> No Travel · {route.no_travel_miles.toFixed(1)} mi</span>}
          {route.unknown_miles > 0 && <span className="unknown">Unknown forecast · {route.unknown_miles.toFixed(1)} mi</span>}
          {recommended && <span className="route-reason">{analysis.recommendation_reason}</span>}
        </button>
      })}
    </div>
  </section>
}
