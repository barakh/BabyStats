from datetime import datetime, timedelta
import json
import os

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

def load_json(path):
    if os.path.exists(path):
        with open(path, 'r', encoding='utf-8') as f:
            try:
                return json.load(f)
            except Exception:
                return []
    return []

def run_analysis(app_state=None):
    if app_state is not None:
        # Resolve paths dynamically from the app_state object if they exist, otherwise fall back to defaults
        base_dir = getattr(app_state, 'base_dir', os.path.dirname(os.path.abspath(__file__)))
        data_dir = getattr(app_state, 'data_dir', os.path.join(base_dir, "data"))
        
        feedings_path = getattr(app_state, 'feedings_path', os.path.join(data_dir, "feedings.json"))
        diapers_path = getattr(app_state, 'diapers_path', os.path.join(data_dir, "diapers.json"))
        measurements_path = getattr(app_state, 'measurements_path', os.path.join(data_dir, "measurements.json"))
        
        feedings_manual_path = getattr(app_state, 'feedings_manual_path', getattr(app_state, 'feedings_manual', os.path.join(data_dir, "feedings_manual.json")))
        diapers_manual_path = getattr(app_state, 'diapers_manual_path', getattr(app_state, 'diapers_manual', os.path.join(data_dir, "diapers_manual.json")))
        measurements_manual_path = getattr(app_state, 'measurements_manual_path', getattr(app_state, 'measurements_manual', os.path.join(data_dir, "measurements_manual.json")))
        vitamins_manual_path = getattr(app_state, 'vitamins_manual_path', getattr(app_state, 'vitamins_manual', os.path.join(data_dir, "vitamins_manual.json")))
        sterilizations_manual_path = getattr(app_state, 'sterilizations_manual_path', getattr(app_state, 'sterilizations_manual', os.path.join(data_dir, "sterilizations_manual.json")))
        pumpings_manual_path = getattr(app_state, 'pumpings_manual_path', getattr(app_state, 'pumpings_manual', os.path.join(data_dir, "pumpings_manual.json")))
        bottle_timer_path = getattr(app_state, 'bottle_timer_path', getattr(app_state, 'bottle_timer_file', os.path.join(data_dir, "bottle_timer.json")))
        output_html_path = getattr(app_state, 'output_html_path', getattr(app_state, 'html_file_path', os.path.join(base_dir, "baby_status_analysis.html")))
    else:
        config = DashboardConfig()
        feedings_path = config.feedings_path
        diapers_path = config.diapers_path
        measurements_path = config.measurements_path
        feedings_manual_path = config.feedings_manual_path
        diapers_manual_path = config.diapers_manual_path
        measurements_manual_path = config.measurements_manual_path
        vitamins_manual_path = config.vitamins_manual_path
        sterilizations_manual_path = config.sterilizations_manual_path
        pumpings_manual_path = config.pumpings_manual_path
        bottle_timer_path = config.bottle_timer_path
        output_html_path = config.output_html_path

    feedings = load_json(feedings_path) + load_json(feedings_manual_path)
    diapers = load_json(diapers_path) + load_json(diapers_manual_path)
    measurements = load_json(measurements_path) + load_json(measurements_manual_path)
    vitamins = load_json(vitamins_manual_path)
    sterilizations = load_json(sterilizations_manual_path)
    pumpings = load_json(pumpings_manual_path)
    
    # Load bottle timer (dict, not list)
    bottle_timer = {}
    if os.path.exists(bottle_timer_path):
        with open(bottle_timer_path, 'r', encoding='utf-8') as f:
            try:
                bottle_timer = json.load(f)
            except Exception:
                bottle_timer = {}
    
    # Sort them chronologically
    feedings.sort(key=lambda x: x['timestamp'])
    diapers.sort(key=lambda x: x['timestamp'])
    measurements.sort(key=lambda x: x['timestamp'])
    vitamins.sort(key=lambda x: x['timestamp'])
    sterilizations.sort(key=lambda x: x['timestamp'])
    pumpings.sort(key=lambda x: x['timestamp'])
    
    # Construct all_events dynamically by merging and sorting
    all_events = feedings + diapers + measurements + vitamins + sterilizations + pumpings
    all_events.sort(key=lambda x: x['timestamp'])

    # 1. Define date range dynamically based on all events
    all_dates = [ev['date'] for ev in all_events if 'date' in ev]
    start_date = min(all_dates) if all_dates else "2026-07-14"
    end_date = max(all_dates) if all_dates else "2026-08-02"
    
    # Generate all dates in range
    dates = []
    curr = datetime.strptime(start_date, "%Y-%m-%d")
    end = datetime.strptime(end_date, "%Y-%m-%d")
    while curr <= end:
        dates.append(curr.strftime("%Y-%m-%d"))
        curr += timedelta(days=1)

    # 2. Daily totals initialization
    daily_data = {d: {
        'date': d,
        'date_formatted': datetime.strptime(d, "%Y-%m-%d").strftime("%d/%m"),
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
        'bilirubin': None
    } for d in dates}

    # Populate feedings
    for f in feedings:
        d = f['date']
        if d in daily_data:
            amt = f['amount_ml']
            t = f['feed_type']
            if t == 'formula':
                daily_data[d]['formula'] += amt if amt else 0
                daily_data[d]['total_ml'] += amt if amt else 0
            elif t == 'breast_milk':
                daily_data[d]['breast_milk'] += amt if amt else 0
                daily_data[d]['total_ml'] += amt if amt else 0
            elif t == 'colostrum':
                daily_data[d]['colostrum'] += amt if amt else 0
                daily_data[d]['total_ml'] += amt if amt else 0
            elif t == 'mixed':
                daily_data[d]['mixed'] += amt if amt else 0
                daily_data[d]['total_ml'] += amt if amt else 0
            elif t == 'unspecified_bottle':
                daily_data[d]['unspecified_bottle'] += amt if amt else 0
                daily_data[d]['total_ml'] += amt if amt else 0
            elif t == 'breastfeeding':
                daily_data[d]['breastfeeding_count'] += 1

    # Populate pumpings
    for p in pumpings:
        d = p['date']
        if d in daily_data:
            amt = p['amount_ml']
            daily_data[d]['pumping_ml'] += amt if amt else 0

    # Populate diapers
    for dp in diapers:
        d = dp['date']
        if d in daily_data:
            if dp['pee']:
                daily_data[d]['pee_count'] += 1
            if dp['poop']:
                daily_data[d]['poop_count'] += 1

    # Populate measurements
    # We carry forward weight and bilirubin if there are gaps for visualization, 
    # but for raw plotting we only use actual measurements.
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

    # Initialize all weight_estimate fields to None
    for d in dates:
        daily_data[d]['weight_estimate'] = None

    # Calculate weight estimates (interpolation and extrapolation)
    logged_dates = sorted(list(weights_logged.keys()))
    if len(logged_dates) >= 2:
        first_d_str = logged_dates[0]
        last_d_str = logged_dates[-1]
        first_dt = datetime.strptime(first_d_str, "%Y-%m-%d")
        last_dt = datetime.strptime(last_d_str, "%Y-%m-%d")
        
        # Backward linear rate (between first and second, or overall first to last)
        total_days = (last_dt - first_dt).days
        total_weight_diff = weights_logged[last_d_str] - weights_logged[first_d_str]
        daily_rate_back = total_weight_diff / total_days if total_days > 0 else 10.0
        
        # Sort dates to perform step-by-step assignments
        # 1. Fill actuals and linear interpolations for past/present logged ranges
        for d in dates:
            curr_dt = datetime.strptime(d, "%Y-%m-%d")
            if d in weights_logged:
                daily_data[d]['weight_estimate'] = weights_logged[d]
            elif curr_dt < first_dt:
                # Extrapolate backwards linearly
                days_diff = (first_dt - curr_dt).days
                daily_data[d]['weight_estimate'] = round(weights_logged[first_d_str] - daily_rate_back * days_diff, 1)
            elif curr_dt <= last_dt:
                # Interpolate between logged dates
                d1 = max([ld for ld in logged_dates if ld < d])
                d2 = min([ld for ld in logged_dates if ld > d])
                dt1 = datetime.strptime(d1, "%Y-%m-%d")
                dt2 = datetime.strptime(d2, "%Y-%m-%d")
                
                span_days = (dt2 - dt1).days
                elapsed_days = (curr_dt - dt1).days
                w1 = weights_logged[d1]
                w2 = weights_logged[d2]
                
                daily_data[d]['weight_estimate'] = round(w1 + (w2 - w1) * (elapsed_days / span_days), 1)

        # 2. Forward Extrapolation using the Nutrition-Driven Dynamic Growth Model!
        curr_weight = weights_logged[last_d_str]
        forward_dates = [d for d in dates if datetime.strptime(d, "%Y-%m-%d") > last_dt]
        for d in forward_dates:
            total_ml = daily_data[d]['total_ml']
            bf_count = daily_data[d]['breastfeeding_count']
            
            # Nutrition volume: formula/pumped-milk ml + 50ml per direct breastfeeding session
            est_volume = total_ml + (bf_count * 50)
            
            # If the date is the very last day in the timeline (which might be in progress),
            # we avoid artificial drops by copying a healthy baseline.
            if d == dates[-1]:
                daily_gain = 25.0
            else:
                w_kg = curr_weight / 1000.0
                maintenance = 150.0 * w_kg  # 150ml per kg is standard newborn maintenance
                excess = est_volume - maintenance
                daily_gain = excess / 8.0   # roughly 8ml of excess milk translates to 1g of weight gain
                
                # Physiological growth bounds for a healthy baby (between 15g and 40g per day)
                daily_gain = max(15.0, min(40.0, daily_gain))
                
            curr_weight += daily_gain
            daily_data[d]['weight_estimate'] = round(curr_weight, 1)
            
    elif len(logged_dates) == 1:
        single_d_str = logged_dates[0]
        single_dt = datetime.strptime(single_d_str, "%Y-%m-%d")
        
        # Backward simple extrapolation
        for d in dates:
            curr_dt = datetime.strptime(d, "%Y-%m-%d")
            if curr_dt < single_dt:
                days_diff = (single_dt - curr_dt).days
                daily_data[d]['weight_estimate'] = round(weights_logged[single_d_str] - 15.0 * days_diff, 1)
            elif curr_dt == single_dt:
                daily_data[d]['weight_estimate'] = weights_logged[single_d_str]
                
        # Forward Dynamic simulation from single point
        curr_weight = weights_logged[single_d_str]
        forward_dates = [d for d in dates if datetime.strptime(d, "%Y-%m-%d") > single_dt]
        for d in forward_dates:
            total_ml = daily_data[d]['total_ml']
            bf_count = daily_data[d]['breastfeeding_count']
            est_volume = total_ml + (bf_count * 50)
            
            if d == dates[-1]:
                daily_gain = 25.0
            else:
                w_kg = curr_weight / 1000.0
                maintenance = 150.0 * w_kg
                excess = est_volume - maintenance
                daily_gain = excess / 8.0
                daily_gain = max(15.0, min(40.0, daily_gain))
                
            curr_weight += daily_gain
            daily_data[d]['weight_estimate'] = round(curr_weight, 1)

    # 3. Calculate Hourly feeding rhythm
    hourly_counts = [0] * 24
    hourly_volumes = [0] * 24
    hourly_feed_counts = [0] * 24 # only bottle feeds with amounts
    for f in feedings:
        try:
            dt = datetime.fromisoformat(f['timestamp'])
            h = dt.hour
            hourly_counts[h] += 1
            if f['amount_ml']:
                hourly_volumes[h] += f['amount_ml']
                hourly_feed_counts[h] += 1
        except Exception:
            pass

    hourly_avg_volume = [round(hourly_volumes[i] / hourly_feed_counts[i], 1) if hourly_feed_counts[i] > 0 else 0 for i in range(24)]

    # 4. Parenting Co-Op Statistics (Barak vs Tamar)
    parent_stats = {
        'Barak': {'feedings': 0, 'diapers': 0, 'measurements': 0, 'total': 0},
        'Tamar': {'feedings': 0, 'diapers': 0, 'measurements': 0, 'total': 0}
    }

    for ev in all_events:
        sender = ev['sender']
        # Map sender name to simple categories
        parent_key = None
        if 'Barak' in sender or 'barak' in sender.lower():
            parent_key = 'Barak'
        elif 'תמר' in sender or 'Tamar' in sender or 'Wonder Woman' in sender:
            parent_key = 'Tamar'
        
        if parent_key:
            parent_stats[parent_key]['total'] += 1
            t = ev['type']
            if t == 'feeding':
                parent_stats[parent_key]['feedings'] += 1
            elif t == 'diaper':
                parent_stats[parent_key]['diapers'] += 1
            elif t == 'weight' or t == 'bilirubin':
                parent_stats[parent_key]['measurements'] += 1

    # 5. General summary insights
    # 4.5. Breastmilk Pumping Statistics
    total_pumping_volume = sum(p['amount_ml'] for p in pumpings if p.get('amount_ml') is not None)
    pumping_count = len(pumpings)
    avg_pumping_volume = round(total_pumping_volume / pumping_count, 1) if pumping_count > 0 else 0.0

    bottle_feeds = [f for f in feedings if f['amount_ml'] is not None]
    breast_feeds = [f for f in feedings if f['feed_type'] == 'breastfeeding']
    
    total_bottle_volume = sum(f['amount_ml'] for f in bottle_feeds)
    avg_bottle_size = round(total_bottle_volume / len(bottle_feeds), 1) if bottle_feeds else 0
    max_bottle_feed = max(bottle_feeds, key=lambda x: x['amount_ml']) if bottle_feeds else None
    
    total_pees = sum(1 for dp in diapers if dp['pee'])
    total_poops = sum(1 for dp in diapers if dp['poop'])
    
    # Calculate weight gain
    w_dates = sorted(weights_logged.keys())
    weight_gain_str = "אין מספיק נתונים"
    if len(w_dates) >= 2:
        start_w = weights_logged[w_dates[0]]
        end_w = weights_logged[w_dates[-1]]
        weight_gain_str = f"עלייה של {end_w - start_w} גרם (מ-{start_w}g ל-{end_w}g)"

    final_est_weight = daily_data[end_date]['weight_estimate'] if (end_date in daily_data and daily_data[end_date]['weight_estimate'] is not None) else 3015.7
    
    # Calculate average daily rate from first weight to final estimated weight
    daily_rate = 25.0  # fallback
    if len(w_dates) >= 1:
        first_d_str = w_dates[0]
        first_dt = datetime.strptime(first_d_str, "%Y-%m-%d")
        last_dt = datetime.strptime(end_date, "%Y-%m-%d")
        total_days = (last_dt - first_dt).days
        total_weight_diff = final_est_weight - weights_logged[first_d_str]
        daily_rate = total_weight_diff / total_days if total_days > 0 else 25.0
    start_date_formatted = datetime.strptime(start_date, "%Y-%m-%d").strftime("%d/%m/%Y")
    end_date_formatted = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d/%m/%Y")
    end_day_short = datetime.strptime(end_date, "%Y-%m-%d").strftime("%d/%m")

    # Prepare data for Javascript injection
    daily_data_list = [daily_data[d] for d in dates]

    # Optimize page size by only sending the last 150 events to the client
    recent_events_subset = all_events[-150:] if len(all_events) > 150 else all_events

    # Parenting Co-Op calculations to avoid ZeroDivisionError
    total_reports = parent_stats['Tamar']['total'] + parent_stats['Barak']['total']
    if total_reports > 0:
        tamar_pct = round(parent_stats['Tamar']['total'] / total_reports * 100, 1)
        barak_pct = round(parent_stats['Barak']['total'] / total_reports * 100, 1)
    else:
        tamar_pct = 50.0
        barak_pct = 50.0
    
    # Generate interactive HTML dashboard
    # Generate interactive HTML dashboard
    context = {
        'start_date_formatted': start_date_formatted,
        'end_date_formatted': end_date_formatted,
        'days_count': len(dates),
        'bottle_liters': f"{total_bottle_volume / 1000:.2f}",
        'bottle_feeds_count': len(bottle_feeds),
        'avg_bottle_size': avg_bottle_size,
        'max_bottle_feed_ml': max_bottle_feed['amount_ml'] if max_bottle_feed else 0,
        'avg_diapers_per_day': round((total_pees + total_poops) / len(dates), 1),
        'total_diapers': total_pees + total_poops,
        'total_pees': total_pees,
        'total_poops': total_poops,
        'final_weight_kg': f"{final_est_weight / 1000:.3f}",
        'end_day_short': end_day_short,
        'daily_rate': f"{daily_rate:.1f}",
        'total_pumping_ml': total_pumping_volume,
        'avg_pumping_ml': f"{avg_pumping_volume:.1f}",
        'pumping_count': pumping_count,
        'tamar_total': parent_stats['Tamar']['total'],
        'tamar_pct': tamar_pct,
        'tamar_feedings': parent_stats['Tamar']['feedings'],
        'tamar_diapers': parent_stats['Tamar']['diapers'],
        'tamar_measurements': parent_stats['Tamar']['measurements'],
        'barak_total': parent_stats['Barak']['total'],
        'barak_pct': barak_pct,
        'barak_feedings': parent_stats['Barak']['feedings'],
        'barak_diapers': parent_stats['Barak']['diapers'],
        'barak_measurements': parent_stats['Barak']['measurements'],
        'total_events_count': len(all_events),
        'daily_data_json': json.dumps(daily_data_list, ensure_ascii=False),
        'all_events_json': json.dumps(recent_events_subset, ensure_ascii=False),
        'bottle_timer_json': json.dumps(bottle_timer, ensure_ascii=False),
        'hourly_avg_json': json.dumps(hourly_avg_volume),
    }

    html_content = render_template("dashboard.html", **context)


    with open(output_html_path, 'w', encoding='utf-8') as f:
        f.write(html_content)

    print(f"Successfully generated HTML dashboard at: {output_html_path}")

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
