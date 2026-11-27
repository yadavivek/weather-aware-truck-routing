# Eight-minute walkthrough script

**0:00–0:45 · Introduce the trip planner.** Open the dashboard and explain that route weather is evaluated at expected checkpoint arrival times. Point out the disclosure on commercial truck restrictions.

**0:45–2:00 · Analyze a live trip.** Search for New York, NY and Philadelphia, PA. Select the list options, use a near-term departure, enter 35,000 lb and choose 25-mile checkpoints. Submit the trip. If the provider returns fewer alternatives, show the returned count and explain that it depends on the road network and routing provider.

**2:00–3:15 · Compare routes.** Point to mileage, duration, arrival, Severe/High miles and average risk. Read the recommendation reason. Click another route to highlight it, then inspect a checkpoint to show the ETA and forecast inputs.

**3:15–4:30 · Show the corridor forecast.** Toggle the heatmap and scrub from hour zero to hour 48. Point out the selected forecast time, the risk legend and the sample spacing. Show that the ETA-based recommendation stays fixed.

**4:30–6:00 · Walk through the backend.** Show `risk.py` for the thresholds and strict load comparisons, `checkpoints.py` for geometry and step durations, and `recommend.py` for the assessment tie-breakers and the additional No Travel policy. Explain the treatment of missing weather and distance-weighted mileage.

**6:00–7:00 · Show provider and failure handling.** Open `providers.py` and the API documentation. Explain weather units, caching, timeouts and quota errors. Open the health endpoint alongside the app.

**7:00–8:00 · Show verification and startup.** Run or display current backend and frontend test results. Show Docker Compose and the README. Close on the running dashboard and include the actual repository and deployment URLs in the recording description.
