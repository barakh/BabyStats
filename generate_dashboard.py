from collections import namedtuple
from datetime import datetime, timedelta
import json
import os
from operator import itemgetter

from templating import render_template

class DashboardConfig:
    def __init__(self, base_dir=None, data_dir=None):
        self.base_dir = base_dir or os.path.dirname(os.path.abspath(__file__))
        self.data_dir = data_dir or os.path.join(self.base_dir, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        self.feedings_path = os.path.join(self.data_dir, "feedings.json")
        self.diapers_path = os.path.join(self.data_dir, "diapers.json")
        self.measurements_path = os.path.join(self.data_dir, "measurements.json")
        self.feedings_manual_path = os.path.join(self.data_dir, "feedings_manual.json")
        self.diapers_manual_path = os.path.join(self.data_dir, "diapers_manual.json")
        self.measurements_manual_path = os.path.join(self.data_dir, "measurements_manual.json")
        self.vitamins_manual_path = os.path.join(self.data_dir, "vitamins_manual.json")
        self.sterilizations_manual_path = os.path.join(self.data_dir, "sterilizations_manual.json")
        self.pumpings_manual_path = os.path.join(self.data_dir, "pumpings_manual.json")
        self.bottle_timer_path = os.path.join(self.data_dir, "bottle_timer.json")
        self.output_html_path = os.path.join(self.base_dir, "baby_status_analysis.html")

Paths = namedtuple("Paths", [
    "feedings_path",
    "diapers_path",
    "measurements_path",
    "feedings_manual_path",
    "diapers_manual_path",
    "measurements_manual_path",
    "vitamins_manual_path",
    "sterilizations_manual_path",
    "pumpings_manual_path",
    "bottle_timer_path",
    "output_html_path",
])

# Feed types (excluding direct breastfeeding) map to their daily totals bucket.
FEED_TOTAL_KEYS = {
    'formula': 'formula',
    'breast_milk': 'breast_milk',
    'colostrum': 'colostrum',
    'mixed': 'mixed',
    'unspecified_bottle': 'unspecified_bottle',
}


def load_json(path, default=None):
    """Load a JSON file, returning `default` (an empty list when omitted) if missing or corrupt."""
    fallback = default if default is not None else []
    if os.path.exists(path):
        try:
            with open(path, 'r', encoding='utf-8') as f:
                return json.load(f)
        except Exception:
            print(f"Warning: ignoring corrupt JSON at {path}")
            return fallback
    return fallback


def _to_datetime(date_str):
    return datetime.strptime(date_str, "%Y-%m-%d")


def _sort_by_timestamp(events):
    events.sort(key=itemgetter('timestamp'))
    return events


def _empty_day(date_str):
    return {
        'date': date_str,
        'date_formatted': _to_datetime(date_str).strftime("%d/%m"),
        'formula': 0,
        'breast_milk': 0,
        'colostrum': 0,
        'mixed': 0,
        'unspecified_bottle': 0,
        'total_ml': 0,
        'breastfeeding_count': 0,
        'pee_count': 0,
        'poop_count': 0,
        'pumping_ml': 0,
        'weight': None,
        'bilirubin': None,
    }


def resolve_paths(app_state=None):
    """Resolve every input/output file path, either from app_state or the defaults."""
    if app_state is None:
        config = DashboardConfig()
        return Paths(
            feedings_path=config.feedings_path,
            diapers_path=config.diapers_path,
            measurements_path=config.measurements_path,
            feedings_manual_path=config.feedings_manual_path,
            diapers_manual_path=config.diapers_manual_path,
            measurements_manual_path=config.measurements_manual_path,
            vitamins_manual_path=config.vitamins_manual_path,
            sterilizations_manual_path=config.sterilizations_manual_path,
            pumpings_manual_path=config.pumpings_manual_path,
            bottle_timer_path=config.bottle_timer_path,
            output_html_path=config.output_html_path,
        )

    project_dir = os.path.dirname(os.path.abspath(__file__))
    base_dir = getattr(app_state, 'base_dir', project_dir)
    data_dir = getattr(app_state, 'data_dir', os.path.join(base_dir, "data"))

    def resolve(attr_names, fallback):
        for name in attr_names:
            value = getattr(app_state, name, None)
            if value is not None:
                return value
        return fallback

    return Paths(
        feedings_path=resolve(('feedings_path',), os.path.join(data_dir, "feedings.json")),
        diapers_path=resolve(('diapers_path',), os.path.join(data_dir, "diapers.json")),
        measurements_path=resolve(('measurements_path',), os.path.join(data_dir, "measurements.json")),
        feedings_manual_path=resolve(('feedings_manual_path', 'feedings_manual'), os.path.join(data_dir, "feedings_manual.json")),
        diapers_manual_path=resolve(('diapers_manual_path', 'diapers_manual'), os.path.join(data_dir, "diapers_manual.json")),
        measurements_manual_path=resolve(('measurements_manual_path', 'measurements_manual'), os.path.join(data_dir, "measurements_manual.json")),
        vitamins_manual_path=resolve(('vitamins_manual_path', 'vitamins_manual'), os.path.join(data_dir, "vitamins_manual.json")),
        sterilizations_manual_path=resolve(('sterilizations_manual_path', 'sterilizations_manual'), os.path.join(data_dir, "sterilizations_manual.json")),
        pumpings_manual_path=resolve(('pumpings_manual_path', 'pumpings_manual'), os.path.join(data_dir, "pumpings_manual.json")),
        bottle_timer_path=resolve(('bottle_timer_path', 'bottle_timer_file'), os.path.join(data_dir, "bottle_timer.json")),
        output_html_path=resolve(('output_html_path', 'html_file_path'), os.path.join(base_dir, "baby_status_analysis.html")),
    )


def load_all_data(paths):
    """Load, merge and sort every event dataset, plus the bottle timer."""
    feedings = _sort_by_timestamp(load_json(paths.feedings_path) + load_json(paths.feedings_manual_path))
    diapers = _sort_by_timestamp(load_json(paths.diapers_path) + load_json(paths.diapers_manual_path))
    measurements = _sort_by_timestamp(load_json(paths.measurements_path) + load_json(paths.measurements_manual_path))
    vitamins = _sort_by_timestamp(load_json(paths.vitamins_manual_path))
    sterilizations = _sort_by_timestamp(load_json(paths.sterilizations_manual_path))
    pumpings = _sort_by_timestamp(load_json(paths.pumpings_manual_path))

    all_events = _sort_by_timestamp(feedings + diapers + measurements + vitamins + sterilizations + pumpings)

    # Bottle timer is a single dict (not a list)
    bottle_timer = load_json(paths.bottle_timer_path, {})

    return feedings, diapers, measurements, vitamins, sterilizations, pumpings, bottle_timer, all_events


def date_range(start_date, end_date):
    dates = []
    curr = _to_datetime(start_date)
    end = _to_datetime(end_date)
    while curr <= end:
        dates.append(curr.strftime("%Y-%m-%d"))
        curr += timedelta(days=1)
    return dates


def build_daily_data(dates, feedings, diapers, pumpings, measurements):
    """Aggregate per-day totals, returning daily_data plus logged weights/bilirubin by date."""
    daily_data = {d: _empty_day(d) for d in dates}

    for f in feedings:
        d = f['date']
        if d not in daily_data:
            continue
        t = f['feed_type']
        if t == 'breastfeeding':
            daily_data[d]['breastfeeding_count'] += 1
        else:
            bucket = FEED_TOTAL_KEYS.get(t)
            if bucket:
                amt = f['amount_ml'] or 0
                daily_data[d][bucket] += amt
                daily_data[d]['total_ml'] += amt

    for p in pumpings:
        d = p['date']
        if d in daily_data:
            daily_data[d]['pumping_ml'] += p['amount_ml'] or 0

    for dp in diapers:
        d = dp['date']
        if d in daily_data:
            if dp['pee']:
                daily_data[d]['pee_count'] += 1
            if dp['poop']:
                daily_data[d]['poop_count'] += 1

    weights_logged = {}
    bilirubin_logged = {}
    for m in measurements:
        d = m['date']
        if d in daily_data:
            if m['type'] == 'weight':
                daily_data[d]['weight'] = m['value']
                weights_logged[d] = m['value']
            elif m['type'] == 'bilirubin':
                daily_data[d]['bilirubin'] = m['value']
                bilirubin_logged[d] = m['value']

    return daily_data, weights_logged, bilirubin_logged


def _forward_extrapolate(daily_data, start_dt, start_weight):
    """Project weights after start_dt with the nutrition-driven growth model."""
    last_date = list(daily_data)[-1]
    curr_weight = start_weight
    for d, day in daily_data.items():
        if _to_datetime(d) <= start_dt:
            continue
        est_volume = day['total_ml'] + day['breastfeeding_count'] * 50

        # The very last day may be in progress, so fall back to a healthy baseline.
        if d == last_date:
            daily_gain = 25.0
        else:
            w_kg = curr_weight / 1000.0
            maintenance = 150.0 * w_kg  # 150ml per kg is standard newborn maintenance
            excess = est_volume - maintenance
            daily_gain = excess / 8.0   # roughly 8ml of excess milk translates to 1g of weight gain
            daily_gain = max(15.0, min(40.0, daily_gain))  # physiological bounds for a healthy baby

        curr_weight += daily_gain
        day['weight_estimate'] = round(curr_weight, 1)


def compute_weight_estimates(daily_data, weights_logged):
    """Fill daily_data[...]['weight_estimate'] via interpolation and extrapolation."""
    for day in daily_data.values():
        day['weight_estimate'] = None

    logged_dates = sorted(weights_logged.keys())
    if len(logged_dates) >= 2:
        first_d_str, last_d_str = logged_dates[0], logged_dates[-1]
        first_dt = _to_datetime(first_d_str)
        last_dt = _to_datetime(last_d_str)

        # Backward linear rate between the first and last logged weights
        total_days = (last_dt - first_dt).days
        total_weight_diff = weights_logged[last_d_str] - weights_logged[first_d_str]
        daily_rate_back = total_weight_diff / total_days if total_days > 0 else 10.0

        for d, day in daily_data.items():
            curr_dt = _to_datetime(d)
            if d in weights_logged:
                day['weight_estimate'] = weights_logged[d]
            elif curr_dt < first_dt:
                days_diff = (first_dt - curr_dt).days
                day['weight_estimate'] = round(weights_logged[first_d_str] - daily_rate_back * days_diff, 1)
            elif curr_dt <= last_dt:
                # Linear interpolation between the surrounding logged dates
                d1 = max(ld for ld in logged_dates if ld < d)
                d2 = min(ld for ld in logged_dates if ld > d)
                span_days = (_to_datetime(d2) - _to_datetime(d1)).days
                elapsed_days = (curr_dt - _to_datetime(d1)).days
                w1, w2 = weights_logged[d1], weights_logged[d2]
                day['weight_estimate'] = round(w1 + (w2 - w1) * (elapsed_days / span_days), 1)

        _forward_extrapolate(daily_data, last_dt, weights_logged[last_d_str])

    elif len(logged_dates) == 1:
        single_d_str = logged_dates[0]
        single_dt = _to_datetime(single_d_str)

        for d, day in daily_data.items():
            curr_dt = _to_datetime(d)
            if curr_dt < single_dt:
                days_diff = (single_dt - curr_dt).days
                day['weight_estimate'] = round(weights_logged[single_d_str] - 15.0 * days_diff, 1)
            elif curr_dt == single_dt:
                day['weight_estimate'] = weights_logged[single_d_str]

        _forward_extrapolate(daily_data, single_dt, weights_logged[single_d_str])


def compute_hourly_profile(feedings):
    """Return the average feeding volume (ml) for each of the 24 hours."""
    hourly_volumes = [0] * 24
    hourly_feed_counts = [0] * 24
    for f in feedings:
        try:
            h = datetime.fromisoformat(f['timestamp']).hour
        except Exception:
            continue
        if f['amount_ml']:
            hourly_volumes[h] += f['amount_ml']
            hourly_feed_counts[h] += 1

    return [
        round(hourly_volumes[i] / hourly_feed_counts[i], 1) if hourly_feed_counts[i] > 0 else 0
        for i in range(24)
    ]


def compute_parent_stats(all_events):
    """Tally report counts per parent (Barak vs Tamar) and per event type."""
    parent_stats = {
        'Barak': {'feedings': 0, 'diapers': 0, 'measurements': 0, 'total': 0},
        'Tamar': {'feedings': 0, 'diapers': 0, 'measurements': 0, 'total': 0},
    }
    for ev in all_events:
        sender = ev['sender']
        parent_key = None
        if 'Barak' in sender or 'barak' in sender.lower():
            parent_key = 'Barak'
        elif 'תמר' in sender or 'Tamar' in sender or 'Wonder Woman' in sender:
            parent_key = 'Tamar'
        if not parent_key:
            continue

        parent_stats[parent_key]['total'] += 1
        t = ev['type']
        if t == 'feeding':
            parent_stats[parent_key]['feedings'] += 1
        elif t == 'diaper':
            parent_stats[parent_key]['diapers'] += 1
        elif t in ('weight', 'bilirubin'):
            parent_stats[parent_key]['measurements'] += 1

    return parent_stats


def _bilirubin_status(value):
    """Human-readable jaundice status derived from the latest bilirubin level (mg/dL)."""
    if value < 15.0:
        return "מצוין ותקין ✅"
    if value <= 18.0:
        return "במעקב צמוד 👀"
    return "מומלץ ייעוץ רפואי ⚠️"


def _bilirubin_banner(value):
    """One-line jaundice headline for the card, matching the numeric status."""
    if value < 15.0:
        return "חופשי מבדיקות! 🎉"
    if value <= 18.0:
        return "במעקב צמוד של הרופא 🩺"
    return "יש לפנות לייעוץ רפואי ⚠️"


def compute_summaries(end_date, feedings, diapers, pumpings, weights_logged, bilirubin_logged, daily_data, parent_stats):
    """Compute headline statistics consumed by the dashboard cards and charts."""
    total_pumping_volume = sum(p['amount_ml'] for p in pumpings if p.get('amount_ml') is not None)
    pumping_count = len(pumpings)
    avg_pumping_volume = round(total_pumping_volume / pumping_count, 1) if pumping_count > 0 else 0.0

    bottle_feeds = [f for f in feedings if f['amount_ml'] is not None]
    total_bottle_volume = sum(f['amount_ml'] for f in bottle_feeds)
    avg_bottle_size = round(total_bottle_volume / len(bottle_feeds), 1) if bottle_feeds else 0
    max_bottle_feed = max(bottle_feeds, key=lambda x: x['amount_ml']) if bottle_feeds else None

    total_pees = sum(1 for dp in diapers if dp['pee'])
    total_poops = sum(1 for dp in diapers if dp['poop'])

    w_dates = sorted(weights_logged.keys())
    final_est_weight = daily_data[end_date]['weight_estimate'] if (end_date in daily_data and daily_data[end_date]['weight_estimate'] is not None) else 3015.7

    # Average daily rate from the first logged weight to the final estimate
    daily_rate = 25.0  # fallback
    if len(w_dates) >= 1:
        first_dt = _to_datetime(w_dates[0])
        last_dt = _to_datetime(end_date)
        total_days = (last_dt - first_dt).days
        total_weight_diff = final_est_weight - weights_logged[w_dates[0]]
        daily_rate = total_weight_diff / total_days if total_days > 0 else 25.0

    # Most recent logged weight, for the "actual weight" card line
    if weights_logged:
        last_w_date = max(weights_logged)
        actual_weight_kg = f"{weights_logged[last_w_date] / 1000:.3f}"
        actual_weight_date = _to_datetime(last_w_date).strftime("%d/%m")
    else:
        actual_weight_kg = "--"
        actual_weight_date = "--"

    # "חצינו 3 קילו" is only shown when the final estimate really crosses 3kg
    weight_milestone_label = "(חצינו 3 קילו! 🎉)" if final_est_weight >= 3000 else ""

    # Jaundice card values and status, all derived from logged bilirubin readings
    if bilirubin_logged:
        peak_b_date = max(bilirubin_logged, key=bilirubin_logged.get)
        latest_b_date = max(bilirubin_logged)
        latest_bilirubin = bilirubin_logged[latest_b_date]
        latest_bilirubin_display = f"{latest_bilirubin:.1f}"
        peak_bilirubin = f"{bilirubin_logged[peak_b_date]:.1f}"
        peak_bilirubin_date = _to_datetime(peak_b_date).strftime("%d/%m")
        bilirubin_status_v = _bilirubin_status(latest_bilirubin)
        bilirubin_banner = _bilirubin_banner(latest_bilirubin)
    else:
        latest_bilirubin_display = "--"
        peak_bilirubin = "--"
        peak_bilirubin_date = "--"
        bilirubin_status_v = "אין נתונים"
        bilirubin_banner = "אין נתונים"

    total_reports = parent_stats['Tamar']['total'] + parent_stats['Barak']['total']
    if total_reports > 0:
        tamar_pct = round(parent_stats['Tamar']['total'] / total_reports * 100, 1)
        barak_pct = round(parent_stats['Barak']['total'] / total_reports * 100, 1)
    else:
        tamar_pct = 50.0
        barak_pct = 50.0

    return {
        'total_pumping_volume': total_pumping_volume,
        'pumping_count': pumping_count,
        'avg_pumping_volume': avg_pumping_volume,
        'total_bottle_volume': total_bottle_volume,
        'bottle_feeds': bottle_feeds,
        'avg_bottle_size': avg_bottle_size,
        'max_bottle_feed': max_bottle_feed,
        'total_pees': total_pees,
        'total_poops': total_poops,
        'final_est_weight': final_est_weight,
        'daily_rate': daily_rate,
        'actual_weight_kg': actual_weight_kg,
        'actual_weight_date': actual_weight_date,
        'weight_milestone_label': weight_milestone_label,
        'latest_bilirubin': latest_bilirubin_display,
        'bilirubin_banner': bilirubin_banner,
        'peak_bilirubin': peak_bilirubin,
        'peak_bilirubin_date': peak_bilirubin_date,
        'bilirubin_status': bilirubin_status_v,
        'tamar_pct': tamar_pct,
        'barak_pct': barak_pct,
    }


def compute_sleep_data(all_events, dates):
    """Detect sleep episodes from gaps longer than 1 hour between non-pumping events.

    Pumping events are excluded from the timeline (they capture parent activity, not
    baby wakefulness). Whenever more than an hour passes between consecutive care
    events (feeding/diaper/measurement/etc.), the baby was probably sleeping: the
    nap is assumed to start 15 minutes after the last event and end at the next event.
    """
    care_events = [ev for ev in all_events if ev.get('type') != 'pumping']
    care_events.sort(key=itemgetter('timestamp'))

    episodes = []
    for i in range(1, len(care_events)):
        prev, nxt = care_events[i - 1], care_events[i]
        try:
            prev_dt = datetime.fromisoformat(prev['timestamp'])
            nxt_dt = datetime.fromisoformat(nxt['timestamp'])
        except Exception:
            continue
        gap_seconds = (nxt_dt - prev_dt).total_seconds()
        if gap_seconds > 3600:
            start_dt = prev_dt + timedelta(minutes=15)
            end_dt = nxt_dt
            hours = (end_dt - start_dt).total_seconds() / 3600.0
            if hours > 0:
                episodes.append({
                    'start': start_dt.isoformat(sep=' '),
                    'end': end_dt.isoformat(sep=' '),
                    'date': start_dt.strftime('%Y-%m-%d'),
                    'date_formatted': start_dt.strftime('%d/%m'),
                    'start_time': start_dt.strftime('%H:%M'),
                    'end_time': end_dt.strftime('%H:%M'),
                    'duration_h': round(hours, 2),
                })

    daily_sleep = {d: 0.0 for d in dates}
    for ep in episodes:
        if ep['date'] in daily_sleep:
            daily_sleep[ep['date']] += ep['duration_h']

    total_hours = sum(ep['duration_h'] for ep in episodes)
    count = len(episodes)
    avg_duration_h = total_hours / count if count else 0.0
    avg_per_day_h = total_hours / len(dates) if dates else 0.0
    longest = max(episodes, key=lambda e: e['duration_h']) if episodes else None

    stats = {
        'episodes': count,
        'total_hours': round(total_hours, 1),
        'avg_duration_min': round(avg_duration_h * 60, 0) if count else 0,
        'avg_per_day_h': round(avg_per_day_h, 1),
        'longest_duration_min': round(longest['duration_h'] * 60) if longest else 0,
        'longest_start': longest['start_time'] if longest else '--',
        'longest_date': longest['date_formatted'] if longest else '--',
    }
    return episodes, daily_sleep, stats


def _hour_diff(h1, h2):
    """Circular hour distance on a 24h clock."""
    return min((h1 - h2) % 24, (h2 - h1) % 24)


def compute_wakeup_prediction(all_events):
    """Estimate the baby's next wakeup by projecting the full sleep-wake cycle.

    Anchored on the last non-pumping event, we add the typical awake period
    (mean gap between events <= 1h) to get the next sleep start, then add a nap
    duration predicted from the median of sleep episodes from the last 3 days
    that started at a similar time of day (+/- 2 hours).
    """
    care_events = [ev for ev in all_events if ev.get('type') in ('feeding', 'diaper')]
    care_events.sort(key=itemgetter('timestamp'))

    timestamps = []
    for ev in care_events:
        try:
            timestamps.append(datetime.fromisoformat(ev['timestamp']))
        except Exception:
            continue
    if not timestamps:
        return None

    awake_gaps = []
    for a, b in zip(timestamps, timestamps[1:]):
        gap = (b - a).total_seconds()
        if 0 < gap <= 3600:
            awake_gaps.append(gap)

    last_dt = timestamps[-1]
    avg_awake_h = (sum(awake_gaps) / len(awake_gaps) / 3600.0) if awake_gaps else 15.0 / 60.0
    sleep_start_dt = last_dt + timedelta(hours=avg_awake_h)

    # Nap duration from the last 3 days, conditioned on the sleep-start hour
    cutoff = sleep_start_dt - timedelta(days=3)
    feeding_diaper = [ev for ev in all_events if ev.get('type') in ('feeding', 'diaper')]
    episodes, _, _ = compute_sleep_data(feeding_diaper, [])
    recent = []
    for ep in episodes:
        try:
            start_dt = datetime.fromisoformat(ep['start'])
        except Exception:
            continue
        if start_dt >= cutoff:
            recent.append((start_dt, ep['duration_h']))

    def _duration_near(hour):
        candidates = sorted(d for s, d in recent if _hour_diff(s.hour, hour) <= 2)
        if len(candidates) >= 2:
            return candidates[len(candidates) // 2]
        if recent:
            all_durations = sorted(d for _, d in recent)
            return all_durations[len(all_durations) // 2]
        return 1.4  # sensible newborn nap fallback

    nap_h = _duration_near(sleep_start_dt.hour)
    wakeup_dt = sleep_start_dt + timedelta(hours=nap_h)

    return {
        'last_event_dt': last_dt,
        'awake_min': round(avg_awake_h * 60),
        'nap_min': round(nap_h * 60),
        'sleep_start_hhmm': sleep_start_dt.strftime('%H:%M'),
        'wakeup_hhmm': wakeup_dt.strftime('%H:%M'),
        'wakeup_date': wakeup_dt.strftime('%d/%m'),
    }


def build_render_context(dates, start_date, end_date, daily_data, all_events, hourly_avg_volume, parent_stats, bottle_timer, summaries, sleep_episodes=None, sleep_daily=None, sleep_stats=None, wakeup_pred=None):
    """Assemble everything the dashboard template needs, ready for token injection."""
    daily_data_list = [daily_data[d] for d in dates]
    recent_events_subset = all_events[-150:] if len(all_events) > 150 else all_events

    sleep_episodes = sleep_episodes or []
    sleep_daily = sleep_daily or {}
    sleep_stats = sleep_stats or {
        'episodes': 0, 'total_hours': 0.0, 'avg_duration_min': 0,
        'avg_per_day_h': 0.0, 'longest_duration_min': 0, 'longest_start': '--', 'longest_date': '--',
    }
    sleep_daily_list = [round(sleep_daily[d], 2) for d in dates]

    wakeup_pred = wakeup_pred or {
        'awake_min': 0, 'nap_min': 0, 'sleep_start_hhmm': '--',
        'wakeup_hhmm': '--', 'wakeup_date': '--',
    }

    start_date_formatted = _to_datetime(start_date).strftime("%d/%m/%Y")
    end_date_formatted = _to_datetime(end_date).strftime("%d/%m/%Y")
    end_day_short = _to_datetime(end_date).strftime("%d/%m")

    return {
        'start_date_formatted': start_date_formatted,
        'end_date_formatted': end_date_formatted,
        'days_count': len(dates),
        'bottle_liters': f"{summaries['total_bottle_volume'] / 1000:.2f}",
        'bottle_feeds_count': len(summaries['bottle_feeds']),
        'avg_bottle_size': summaries['avg_bottle_size'],
        'max_bottle_feed_ml': summaries['max_bottle_feed']['amount_ml'] if summaries['max_bottle_feed'] else 0,
        'avg_diapers_per_day': round((summaries['total_pees'] + summaries['total_poops']) / len(dates), 1),
        'total_diapers': summaries['total_pees'] + summaries['total_poops'],
        'total_pees': summaries['total_pees'],
        'total_poops': summaries['total_poops'],
        'final_weight_kg': f"{summaries['final_est_weight'] / 1000:.3f}",
        'end_day_short': end_day_short,
        'daily_rate': f"{summaries['daily_rate']:.1f}",
        'actual_weight_kg': summaries['actual_weight_kg'],
        'actual_weight_date': summaries['actual_weight_date'],
        'weight_milestone_label': summaries['weight_milestone_label'],
        'latest_bilirubin': summaries['latest_bilirubin'],
        'bilirubin_banner': summaries['bilirubin_banner'],
        'peak_bilirubin': summaries['peak_bilirubin'],
        'peak_bilirubin_date': summaries['peak_bilirubin_date'],
        'bilirubin_status': summaries['bilirubin_status'],
        'total_pumping_ml': summaries['total_pumping_volume'],
        'avg_pumping_ml': f"{summaries['avg_pumping_volume']:.1f}",
        'pumping_count': summaries['pumping_count'],
        'tamar_total': parent_stats['Tamar']['total'],
        'tamar_pct': summaries['tamar_pct'],
        'tamar_feedings': parent_stats['Tamar']['feedings'],
        'tamar_diapers': parent_stats['Tamar']['diapers'],
        'tamar_measurements': parent_stats['Tamar']['measurements'],
        'barak_total': parent_stats['Barak']['total'],
        'barak_pct': summaries['barak_pct'],
        'barak_feedings': parent_stats['Barak']['feedings'],
        'barak_diapers': parent_stats['Barak']['diapers'],
        'barak_measurements': parent_stats['Barak']['measurements'],
        'total_events_count': len(all_events),
        'daily_data_json': json.dumps(daily_data_list, ensure_ascii=False),
        'all_events_json': json.dumps(recent_events_subset, ensure_ascii=False),
        'bottle_timer_json': json.dumps(bottle_timer, ensure_ascii=False),
        'hourly_avg_json': json.dumps(hourly_avg_volume),
        'sleep_episodes_json': json.dumps(sleep_episodes, ensure_ascii=False),
        'sleep_daily_json': json.dumps(sleep_daily_list),
        'sleep_episodes_count': sleep_stats['episodes'],
        'sleep_total_hours': f"{sleep_stats['total_hours']:.1f}",
        'sleep_avg_duration_min': f"{sleep_stats['avg_duration_min']:.0f}",
        'sleep_avg_per_day': f"{sleep_stats['avg_per_day_h']:.1f}",
        'sleep_longest_min': f"{sleep_stats['longest_duration_min']:.0f}",
        'sleep_longest_start': sleep_stats['longest_start'],
        'sleep_longest_date': sleep_stats['longest_date'],
        'wakeup_hhmm': wakeup_pred['wakeup_hhmm'],
        'wakeup_date': wakeup_pred['wakeup_date'],
        'wakeup_sleep_start': wakeup_pred['sleep_start_hhmm'],
        'wakeup_awake_min': f"{wakeup_pred['awake_min']:.0f}",
        'wakeup_nap_min': f"{wakeup_pred['nap_min']:.0f}",
    }


def run_analysis(app_state=None):
    paths = resolve_paths(app_state)

    (feedings, diapers, measurements, vitamins, sterilizations, pumpings,
     bottle_timer, all_events) = load_all_data(paths)

    all_dates = [ev['date'] for ev in all_events if 'date' in ev]
    start_date = min(all_dates) if all_dates else "2026-07-14"
    end_date = max(all_dates) if all_dates else "2026-08-02"
    dates = date_range(start_date, end_date)

    daily_data, weights_logged, bilirubin_logged = build_daily_data(dates, feedings, diapers, pumpings, measurements)
    compute_weight_estimates(daily_data, weights_logged)

    hourly_avg_volume = compute_hourly_profile(feedings)
    parent_stats = compute_parent_stats(all_events)
    summaries = compute_summaries(end_date, feedings, diapers, pumpings, weights_logged, bilirubin_logged, daily_data, parent_stats)
    sleep_episodes, sleep_daily, sleep_stats = compute_sleep_data(all_events, dates)
    wakeup_pred = compute_wakeup_prediction(all_events)

    context = build_render_context(
        dates, start_date, end_date, daily_data, all_events,
        hourly_avg_volume, parent_stats, bottle_timer, summaries,
        sleep_episodes, sleep_daily, sleep_stats, wakeup_pred,
    )
    html_content = render_template("dashboard.html", **context)

    with open(paths.output_html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"Successfully generated HTML dashboard at: {paths.output_html_path}")


if __name__ == "__main__":
    import argparse
    env_data_dir = os.environ.get("DATA_DIR")
    parser = argparse.ArgumentParser(description="Generate Baby Snow Tracker HTML dashboard.")
    parser.add_argument(
        "-d", "--data-dir",
        type=str,
        default=env_data_dir,
        help="Alternative path to the data directory (default: read from DATA_DIR env or 'data')"
    )
    args = parser.parse_args()

    config = DashboardConfig(data_dir=args.data_dir)
    run_analysis(config)