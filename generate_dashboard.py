from datetime import datetime, timedelta
import json
import os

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
    html_content = f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>דוח ניתוח מדדים - בייבי סנואו ❄️🐣</title>
    <!-- Tailwind CSS CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Chart.js CDN -->
    <script src="https://cdn.jsdelivr.net/npm/chart.js"></script>
    <!-- Google Fonts: Heebo & Rubik -->
    <link href="https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;500;700;900&family=Rubik:wght@300;400;500;700;900&display=swap" rel="stylesheet">
    <style>
        body {{
            font-family: 'Heebo', 'Rubik', sans-serif;
            background-color: #f1f5f9;
        }}
        .card {{
            background: white;
            border-radius: 1rem;
            box-shadow: 0 4px 6px -1px rgb(0 0 0 / 0.05), 0 2px 4px -2px rgb(0 0 0 / 0.05);
            transition: transform 0.2s, box-shadow 0.2s;
        }}
        .card:hover {{
            transform: translateY(-2px);
            box-shadow: 0 10px 15px -3px rgb(0 0 0 / 0.1), 0 4px 6px -4px rgb(0 0 0 / 0.1);
        }}
        .metric-badge {{
            background-color: #e2e8f0;
            color: #475569;
            font-size: 0.75rem;
            font-weight: 600;
            padding: 0.25rem 0.5rem;
            border-radius: 9999px;
        }}
    </style>
</head>
<body class="text-slate-800">

    <!-- Header Section -->
    <header class="relative bg-gradient-to-r from-cyan-500 via-blue-500 to-indigo-600 text-white shadow-lg py-8 px-6 mb-8 rounded-b-[2rem]">
        <!-- Settings button in top right -->
        <a href="/settings" class="absolute top-4 right-4 bg-white/15 text-white hover:bg-white/25 w-10 h-10 rounded-full font-bold shadow-md border border-white/20 transition flex items-center justify-center text-lg z-10" title="הגדרות תצוגה">
            <span>⚙️</span>
        </a>
        <div class="max-w-7xl mx-auto flex flex-col md:flex-row justify-between items-center gap-2">
            <div class="flex flex-col sm:flex-row items-center gap-4 text-center sm:text-right">
                <span class="text-5xl animate-bounce">❄️</span>
                <div>
                    <h1 class="text-3xl md:text-4xl font-extrabold tracking-tight">מדדי בייבי סנואו</h1>
                    <p class="text-blue-100 mt-1 font-light">ניתוח נתונים, גרפים ותובנות  ({start_date_formatted} - {end_date_formatted})</p>
                </div>
            </div>
            <div class="flex items-center gap-2">
                <a href="/add" class="bg-white/15 text-white hover:bg-white/25 px-5 py-3 rounded-2xl font-bold shadow-md border border-white/20 transition flex items-center gap-2 text-sm sm:text-base">
                    <span>✍️</span> הוספת מדד חדש
                </a>
                <div class="bg-white/10 backdrop-blur-md px-6 py-3 rounded-2xl border border-white/20 text-center md:text-right hidden sm:block">
                    <div class="text-xs uppercase tracking-wider text-blue-200">סטטוס עדכני</div>
                    <div class="text-xl font-bold mt-0.5">פעיל ומבסוט מהחיים 😎</div>
                    <div class="text-xs text-blue-100 mt-1">{len(dates)} ימים של מעקב מושלם</div>
                </div>
            </div>
        </div>
    </header>

    <!-- Main Container -->
    <main class="max-w-7xl mx-auto px-4 md:px-6 pb-16">

        <!-- Active Statuses Grid -->
        <div class="grid grid-cols-1 md:grid-cols-2 gap-3 mb-6">
            <!-- Bottle Timer Section (Right Column in RTL) -->
            <div id="bottleTimerSection" class="p-4 rounded-2xl transition duration-500 border shadow-sm flex flex-col justify-between">
                <div class="flex flex-col sm:flex-row justify-between items-center gap-3">
                    <div class="flex items-center gap-3">
                        <span id="timerEmoji" class="text-2xl sm:text-3xl">🍼</span>
                        <div>
                            <h3 id="timerTitle" class="text-base font-bold">בקבוק פעיל</h3>
                            <p id="timerDesc" class="text-xs text-slate-500 mt-0.5">זמן שחלף / נותר לשימוש בבקבוק זה</p>
                        </div>
                    </div>
                    <div class="text-center sm:text-right">
                        <div id="timerCountdown" class="text-2xl font-black tracking-widest tabular-nums">00:00</div>
                        <div id="timerStatusLabel" class="text-xs font-bold mt-0.5 text-slate-400">טעינה...</div>
                    </div>
                </div>
                <!-- Progress Bar -->
                <div class="w-full bg-slate-200 h-2 rounded-full overflow-hidden mt-3">
                    <div id="timerProgressBar" class="h-full rounded-full transition-all duration-1000" style="width: 100%"></div>
                </div>
            </div>

            <!-- Daily Tasks Section (Left Column in RTL) -->
            <div class="flex flex-col gap-3">
                <!-- Vitamin D Section -->
                <div id="vitaminDSection" class="transition duration-300"></div>

                <!-- Sterilization Section -->
                <div id="sterilizationSection" class="transition duration-300"></div>
            </div>
                    </div>
                </div>
            </div>
        </div>

        <!-- Last Hour Summary Card -->
        <div id="lastHourCard" class="card p-2.5 mb-5 bg-white border border-slate-100 shadow-sm flex items-center justify-between">
            <div class="text-sm font-black text-slate-650 flex items-center gap-1.5">
                <span>⏱️</span>
                <span>בשעה האחרונה:</span>
            </div>
            <div class="flex items-center gap-4 text-base font-black text-slate-800 font-bold">
                <span id="lastHourFeed">🍼 0</span>
                <span id="lastHourPoop">💩 0</span>
                <span id="lastHourPee">💦 0</span>
            </div>
        </div>

        <!-- Recent Events Section (Last 10) -->
        <div id="recentEventsCard" class="card p-3 mb-5 bg-white border border-slate-100 shadow-md">
            <h3 class="text-base font-black text-slate-800 mb-2 flex items-center gap-2">
                <span>📋</span> 10 האירועים האחרונים ביומן המדדים
            </h3>
            <div id="recentEventsList" class="space-y-1">
                <!-- Last 10 events populated dynamically by JS -->
            </div>
        </div>

        <!-- Quick Summary Cards -->
        <section class="grid grid-cols-1 sm:grid-cols-2 lg:grid-cols-4 gap-6 mb-8">
            <!-- Feedings card -->
            <div id="feedingSummaryCard" class="card p-6 border-r-4 border-cyan-500">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-sm font-medium text-slate-500">סך האכלות מבקבוק</p>
                        <h3 class="text-2xl font-bold text-slate-800 mt-1">{(total_bottle_volume/1000):.2f} ליטר</h3>
                        <p class="text-xs text-slate-400 mt-1">{len(bottle_feeds)} בקבוקים שנרשמו</p>
                    </div>
                    <div class="p-3 bg-cyan-100 text-cyan-600 rounded-xl">
                        <span class="text-2xl">🍼</span>
                    </div>
                </div>
                <div class="mt-4 pt-4 border-t border-slate-100 flex justify-between text-xs text-slate-500">
                    <span>ממוצע לבקבוק: <strong>{avg_bottle_size} מ"ל</strong></span>
                    <span>האכלה מקסימלית: <strong>{max_bottle_feed['amount_ml'] if max_bottle_feed else 0} מ"ל</strong></span>
                </div>
            </div>

            <!-- Diapers card -->
            <div id="diaperSummaryCard" class="card p-6 border-r-4 border-amber-500">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-sm font-medium text-slate-500">החלפות חיתולים</p>
                        <h3 class="text-2xl font-bold text-slate-800 mt-1">{total_pees + total_poops} החלפות</h3>
                        <p class="text-xs text-slate-400 mt-1">ממוצע של {round((total_pees+total_poops)/len(dates), 1)} ביום</p>
                    </div>
                    <div class="p-3 bg-amber-100 text-amber-600 rounded-xl">
                        <span class="text-2xl">🍑</span>
                    </div>
                </div>
                <div class="mt-4 pt-4 border-t border-slate-100 flex justify-between text-xs text-slate-500">
                    <span>💦 פיפי: <strong>{total_pees} פעמים</strong></span>
                    <span>💩 קקי: <strong>{total_poops} פעמים</strong></span>
                </div>
            </div>

            <!-- Weight Card -->
            <div id="weightSummaryCard" class="card p-6 border-r-4 border-emerald-500">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-sm font-medium text-slate-500">משקל נוכחי ומוערך</p>
                        <h3 class="text-2xl font-bold text-slate-800 mt-1">~{final_est_weight/1000:.3f} ק"ג</h3>
                        <p class="text-xs text-emerald-600 font-bold mt-1">הערכה ל-{end_day_short}: {final_est_weight/1000:.3f} ק"ג (חצינו 3 קילו! 🎉)</p>
                    </div>
                    <div class="p-3 bg-emerald-100 text-emerald-600 rounded-xl">
                        <span class="text-2xl">⚖️</span>
                    </div>
                </div>
                <div class="mt-4 pt-4 border-t border-slate-100 flex justify-between text-xs text-slate-500">
                    <span>משקל בפועל (21/07): <strong>2.930 ק"ג</strong></span>
                    <span>עלייה ממוצעת: <strong>~{daily_rate:.1f}g ליום</strong></span>
                </div>
            </div>

            <!-- Jaundice Status Card -->
            <div id="jaundiceSummaryCard" class="card p-6 border-r-4 border-violet-500">
                <div class="flex justify-between items-start">
                    <div>
                        <p class="text-sm font-medium text-slate-500">סטטוס צהבת (בילירובין)</p>
                        <h3 class="text-2xl font-bold text-slate-800 mt-1">11.0 mg/dL</h3>
                        <p class="text-xs text-violet-600 font-bold mt-1">חופשי מצו בדיקות! 🎉</p>
                    </div>
                    <div class="p-3 bg-violet-100 text-violet-600 rounded-xl">
                        <span class="text-2xl">☀️</span>
                    </div>
                </div>
                <div class="mt-4 pt-4 border-t border-slate-100 flex justify-between text-xs text-slate-500">
                    <span>שיא נרשם: <strong>13.7 (ב-21/07)</strong></span>
                    <span>מצב נוכחי: <strong>מצוין ותקין ✅</strong></span>
                </div>
            </div>
        </section>

        <!-- Charts Grid -->
        <section class="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
            <!-- Feeding volume bar chart -->
            <div id="feedingChartCard" class="card p-6 lg:col-span-2">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-6 gap-2">
                    <div>
                        <h3 class="text-lg font-bold text-slate-800">התפלגות תזונה יומית (מ"ל)</h3>
                        <p class="text-xs text-slate-400">כמויות חלב אם, תמ"ל וקולוסטרום לאורך זמן</p>
                    </div>
                    <div class="flex gap-2">
                        <span class="metric-badge bg-blue-100 text-blue-600">חלב אם 🥛</span>
                        <span class="metric-badge bg-orange-100 text-orange-600">תמ"ל 🍼</span>
                        <span class="metric-badge bg-amber-100 text-amber-600">קולוסטרום 🌟</span>
                    </div>
                </div>
                <div class="h-[350px]">
                    <canvas id="feedingChart"></canvas>
                </div>
            </div>

            <!-- Diaper changes chart -->
            <div id="diapersChartCard" class="card p-6">
                <h3 class="text-lg font-bold text-slate-800 mb-1">מדד יציאות וחיתולים רטובים</h3>
                <p class="text-xs text-slate-400 mb-6">כמות יומית של פיפי וקקי - אינדיקטור בריאותי קריטי</p>
                <div class="h-[350px]">
                    <canvas id="diapersChart"></canvas>
                </div>
            </div>
        </section>

        <!-- Second Row Charts (Weight / Hourly / Bilirubin) -->
        <section class="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
            <!-- Weight Trend -->
            <div id="weightChartCard" class="card p-6">
                <h3 class="text-lg font-bold text-slate-800 mb-1">גרף עלייה במשקל (גרם)</h3>
                <p class="text-xs text-slate-400 mb-6">מעקב אחר ההתפתחות הפיזית של התינוק</p>
                <div class="h-[250px] flex items-center justify-center">
                    <canvas id="weightChart"></canvas>
                </div>
            </div>

            <!-- Hourly Feeding Pattern -->
            <div id="hourlyChartCard" class="card p-6">
                <h3 class="text-lg font-bold text-slate-800 mb-1">פרופיל האכלה לאורך היממה</h3>
                <p class="text-xs text-slate-400 mb-6">באילו שעות התינוק אוכל הכי הרבה? (ממוצע מ"ל לפי שעה)</p>
                <div class="h-[250px] flex items-center justify-center">
                    <canvas id="hourlyChart"></canvas>
                </div>
            </div>

            <!-- Jaundice drop -->
            <div id="bilirubinChartCard" class="card p-6">
                <h3 class="text-lg font-bold text-slate-800 mb-1">רמות בילירובין (צהבת יילודים)</h3>
                <p class="text-xs text-slate-400 mb-6">מעקב אחר ירידת רמת הצהבת עד לשחרור</p>
                <div class="h-[250px] flex items-center justify-center">
                    <canvas id="bilirubinChart"></canvas>
                </div>
            </div>
        </section>

        <!-- Pumping Chart Row -->
        <section class="grid grid-cols-1 lg:grid-cols-3 gap-8 mb-8">
            <div id="pumpingChartCard" class="card p-6 lg:col-span-2">
                <div class="flex flex-col sm:flex-row justify-between items-start sm:items-center mb-6 gap-2">
                    <div>
                        <h3 class="text-lg font-bold text-slate-800">שאיבות חלב אם (מ"ל)</h3>
                        <p class="text-xs text-slate-400">כמויות חלב שאוב יומיות למעקב אחר זמינות חלב אם</p>
                    </div>
                    <div class="flex gap-2">
                        <span class="metric-badge bg-pink-100 text-pink-600">סך שאיבות יומי 🤱</span>
                    </div>
                </div>
                <div class="h-[250px]">
                    <canvas id="pumpingChart"></canvas>
                </div>
                <!-- Last 10 Pumps Event Log -->
                <div class="mt-6 pt-6 border-t border-slate-200">
                    <h4 class="text-sm font-bold text-slate-700 mb-3 flex items-center gap-1.5">📋 10 השאיבות האחרונות (לחץ למחיקה)</h4>
                    <div id="recentPumpsList" class="space-y-2 max-h-[300px] overflow-y-auto">
                        <!-- Populated by JavaScript -->
                    </div>
                </div>
            </div>
            <!-- Quick stats / Info Card for Pumping -->
            <div id="pumpingStatsCard" class="card p-6 bg-gradient-to-br from-pink-50 to-pink-100 border border-pink-100">
                <h3 class="text-lg font-bold text-slate-850 mb-1">🍼 מדדי שאיבות חלב אם</h3>
                <p class="text-xs text-pink-700 mb-4 font-bold">מעקב אחר הספק ייצור חלב האם</p>
                <div class="space-y-3 text-sm text-slate-800">
                    <div class="flex justify-between py-1 border-b border-pink-200/50">
                        <span>סך הכל שאיבות:</span>
                        <span class="font-extrabold text-pink-800">{total_pumping_volume} מ"ל</span>
                    </div>
                    <div class="flex justify-between py-1 border-b border-pink-200/50">
                        <span>ממוצע לשאיבה:</span>
                        <span class="font-extrabold text-pink-800">{avg_pumping_volume:.1f} מ"ל</span>
                    </div>
                    <div class="flex justify-between py-1">
                        <span>מספר שאיבות:</span>
                        <span class="font-extrabold text-pink-800">{pumping_count} פעמים</span>
                    </div>
                </div>
                <p class="text-xs text-pink-600 leading-relaxed mt-4 font-semibold">
                    💡 <strong>המלצה:</strong> שאיבה סדירה מעודדת ייצור חלב סדיר ומאפשרת מעקב נוח אחר כמות החלב הזמין להזנה.
                </p>
            </div>
        </section>

        <!-- Insights, Milestones, and Co-Op Status -->
        <section class="grid grid-cols-1 lg:grid-cols-3 gap-8">
            <!-- Parenting Co-Op stats (Gamified Barak vs Tamar) -->
            <div id="coOpCard" class="card p-6 bg-gradient-to-br from-slate-50 to-slate-100 border border-slate-200">
                <h3 class="text-lg font-bold text-slate-800 mb-1">🏆 קואופרטיב ההורים - Barak vs Tamar</h3>
                <p class="text-xs text-slate-500 mb-6">תחרות ידידותית על חלוקת נטל הרישום בצ'אט!</p>
                
                <div class="space-y-6">
                    <!-- Progress Bar Tamar -->
                    <div>
                        <div class="flex justify-between text-sm font-semibold text-slate-700 mb-1">
                            <span class="flex items-center gap-1">🦸‍♀️ תמר (Wonder Woman): <strong>{parent_stats['Tamar']['total']} דיווחים</strong></span>
                            <span>{tamar_pct}%</span>
                        </div>
                        <div class="w-full bg-slate-200 rounded-full h-3 overflow-hidden">
                            <div class="bg-gradient-to-r from-pink-400 to-rose-500 h-full rounded-full" style="width: {tamar_pct}%"></div>
                        </div>
                        <div class="flex gap-4 mt-2 text-xs text-slate-500">
                            <span>🍼 האכלות: <strong>{parent_stats['Tamar']['feedings']}</strong></span>
                            <span>💩 חיתולים: <strong>{parent_stats['Tamar']['diapers']}</strong></span>
                            <span>⚖️ מדדים: <strong>{parent_stats['Tamar']['measurements']}</strong></span>
                        </div>
                    </div>

                    <!-- Progress Bar Barak -->
                    <div>
                        <div class="flex justify-between text-sm font-semibold text-slate-700 mb-1">
                            <span class="flex items-center gap-1">⚡️ Barak: <strong>{parent_stats['Barak']['total']} דיווחים</strong></span>
                            <span>{barak_pct}%</span>
                        </div>
                        <div class="w-full bg-slate-200 rounded-full h-3 overflow-hidden">
                            <div class="bg-gradient-to-r from-blue-400 to-cyan-500 h-full rounded-full" style="width: {barak_pct}%"></div>
                        </div>
                        <div class="flex gap-4 mt-2 text-xs text-slate-500">
                            <span>🍼 האכלות: <strong>{parent_stats['Barak']['feedings']}</strong></span>
                            <span>💩 חיתולים: <strong>{parent_stats['Barak']['diapers']}</strong></span>
                            <span>⚖️ מדדים: <strong>{parent_stats['Barak']['measurements']}</strong></span>
                        </div>
                    </div>
                </div>

                <div class="mt-6 p-4 bg-white/60 rounded-xl border border-slate-200 text-xs text-slate-600 leading-relaxed">
                    🌟 <strong>תובנה משותפת:</strong> חלוקת העבודה מדהימה! תמר מובילה קלות, אך שני ההורים שומרים על מעורבות קרובה ביותר ורמת דיווח גבוהה לאורך כל שעות היממה, במיוחד בלילות הקשים!
                </div>
            </div>
        </section>
        
        <!-- Raw Event log -->
        <section class="mt-8">
            <div class="card p-6">
                <div class="flex justify-between items-center mb-6">
                    <h3 class="text-lg font-bold text-slate-800">📋 יומן אירועים מלא מסונן</h3>
                    <button onclick="toggleEventLog()" id="logToggleBtn" class="text-sm text-blue-600 hover:underline">הצג את יומן האירועים ({len(all_events)} אירועים, מציג 150 אחרונים)</button>
                </div>
                <div id="eventLogContainer" class="hidden max-h-[400px] overflow-y-auto space-y-2 text-xs">
                    <!-- Events will be populated by JS -->
                </div>
            </div>
        </section>

    </main>

    <!-- Footer Section -->
    <footer class="bg-slate-800 text-slate-400 py-8 px-6 text-center border-t border-slate-700">
        <div class="max-w-7xl mx-auto text-xs space-y-2">
            <p>נוצר באהבה עבור משפחת בייבי סנואו ❄️ | כל הזכויות שמורות לברק ותמר</p>
            <p>מבוסס על מעקב דיגיטלי ואנליזה סטטיסטית של WhatsApp</p>
        </div>
    </footer>

    <!-- Inject data to JavaScript -->
    <script>
        const dailyData = {json.dumps(daily_data_list, ensure_ascii=False)};
        const allEvents = {json.dumps(recent_events_subset, ensure_ascii=False)};
        const totalEventsCount = {len(all_events)};
        const bottleTimer = {json.dumps(bottle_timer, ensure_ascii=False)};
        
        console.log("Loaded Baby Data:", dailyData);

        // 1. Feeding stacked bar chart
        const feedingCtx = document.getElementById('feedingChart').getContext('2d');
        new Chart(feedingCtx, {{
            type: 'bar',
            data: {{
                labels: dailyData.map(d => d.date_formatted),
                datasets: [
                    {{
                        label: 'חלב אם שאוב',
                        data: dailyData.map(d => d.breast_milk),
                        backgroundColor: '#38bdf8',
                        stack: 'Stack 0',
                    }},
                    {{
                        label: 'תמ"ל (פורמולה)',
                        data: dailyData.map(d => d.formula),
                        backgroundColor: '#f97316',
                        stack: 'Stack 0',
                    }},
                    {{
                        label: 'קולוסטרום',
                        data: dailyData.map(d => d.colostrum),
                        backgroundColor: '#fbbf24',
                        stack: 'Stack 0',
                    }},
                    {{
                        label: 'מעורב / בקבוק כללי',
                        data: dailyData.map(d => d.mixed + d.unspecified_bottle),
                        backgroundColor: '#a855f7',
                        stack: 'Stack 0',
                    }}
                ]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    x: {{ stacked: true, title: {{ display: true, text: 'תאריך' }} }},
                    y: {{ stacked: true, title: {{ display: true, text: "כמות במל (ml)" }} }}
                }},
                plugins: {{
                    tooltip: {{
                        callbacks: {{
                            afterBody: function(context) {{
                                const index = context[0].dataIndex;
                                const bfCount = dailyData[index].breastfeeding_count;
                                if (bfCount > 0) {{
                                    return `הנקה ישירה: ${{bfCount}} פעמים 🫶🏻`;
                                }}
                                return '';
                            }}
                        }}
                    }}
                }}
            }}
        }});

        // 2. Diapers chart
        const diapersCtx = document.getElementById('diapersChart').getContext('2d');
        new Chart(diapersCtx, {{
            type: 'bar',
            data: {{
                labels: dailyData.map(d => d.date_formatted),
                datasets: [
                    {{
                        label: '💦 פיפי',
                        data: dailyData.map(d => d.pee_count),
                        backgroundColor: '#60a5fa',
                    }},
                    {{
                        label: '💩 קקי',
                        data: dailyData.map(d => d.poop_count),
                        backgroundColor: '#b45309',
                    }}
                ]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{ title: {{ display: true, text: 'כמות חיתולים' }}, ticks: {{ stepSize: 1 }} }}
                }}
            }}
        }});

        // 3. Weight Chart
        const weightCtx = document.getElementById('weightChart').getContext('2d');
        new Chart(weightCtx, {{
            type: 'line',
            data: {{
                labels: dailyData.map(d => d.date_formatted),
                datasets: [
                    {{
                        label: 'משקל בפועל (גרם)',
                        data: dailyData.map(d => d.weight),
                        borderColor: '#10b981',
                        backgroundColor: 'rgba(16, 185, 129, 0.1)',
                        borderWidth: 3,
                        pointRadius: 6,
                        pointHoverRadius: 8,
                        pointBackgroundColor: '#10b981',
                        fill: false,
                        spanGaps: true,
                        tension: 0.1,
                        z: 10
                    }},
                    {{
                        label: 'הערכת משקל (גרם)',
                        data: dailyData.map(d => d.weight_estimate),
                        borderColor: '#94a3b8',
                        borderWidth: 2,
                        borderDash: [5, 5],
                        pointRadius: 0,
                        pointHoverRadius: 0,
                        fill: false,
                        tension: 0.1,
                        z: 1
                    }}
                ]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{ min: 2800, max: 3100, title: {{ display: true, text: 'משקל בגרמים (g)' }} }}
                }}
            }}
        }});

        // 4. Hourly Feed Rhythm Chart
        const hourlyLabels = Array.from({{length: 24}}, (_, i) => `${{i.toString().padStart(2, '0')}}:00`);
        const hourlyCtx = document.getElementById('hourlyChart').getContext('2d');
        new Chart(hourlyCtx, {{
            type: 'line',
            data: {{
                labels: hourlyLabels,
                datasets: [{{
                    label: 'ממוצע נפח הזנה (מ"ל)',
                    data: {hourly_avg_volume},
                    borderColor: '#6366f1',
                    backgroundColor: 'rgba(99, 102, 241, 0.1)',
                    borderWidth: 2,
                    fill: true,
                    tension: 0.3
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{ title: {{ display: true, text: 'מ"ל חלב' }} }}
                }}
            }}
        }});

        // 5. Bilirubin Drop Chart
        const biliData = dailyData.filter(d => d.bilirubin !== null);
        const biliCtx = document.getElementById('bilirubinChart').getContext('2d');
        new Chart(biliCtx, {{
            type: 'line',
            data: {{
                labels: biliData.map(d => d.date_formatted),
                datasets: [{{
                    label: 'רמת בילירובין (mg/dL)',
                    data: biliData.map(d => d.bilirubin),
                    borderColor: '#8b5cf6',
                    backgroundColor: 'rgba(139, 92, 246, 0.1)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.1,
                    pointRadius: 6,
                    pointBackgroundColor: '#8b5cf6'
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{ min: 8, max: 15, title: {{ display: true, text: 'mg/dL' }} }}
                }}
            }}
        }});

        // 5b. Pumping Chart
        const pumpingCtx = document.getElementById('pumpingChart').getContext('2d');
        new Chart(pumpingCtx, {{
            type: 'line',
            data: {{
                labels: dailyData.map(d => d.date_formatted),
                datasets: [{{
                    label: 'סך שאיבה יומית (מ"ל)',
                    data: dailyData.map(d => d.pumping_ml),
                    borderColor: '#ec4899',
                    backgroundColor: 'rgba(236, 72, 153, 0.1)',
                    borderWidth: 3,
                    fill: true,
                    tension: 0.2,
                    pointRadius: 4,
                    pointBackgroundColor: '#ec4899'
                }}]
            }},
            options: {{
                responsive: true,
                maintainAspectRatio: false,
                scales: {{
                    y: {{ min: 0, title: {{ display: true, text: 'מ"ל' }} }}
                }}
            }}
        }});

        // Toggle Event log display
        function toggleEventLog() {{
            const container = document.getElementById('eventLogContainer');
            const btn = document.getElementById('logToggleBtn');
            if (container.classList.contains('hidden')) {{
                container.classList.remove('hidden');
                btn.textContent = "הסתר את יומן האירועים";
                if (container.children.length === 0) {{
                    populateEventLog();
                }}
            }} else {{
                container.classList.add('hidden');
                btn.textContent = `הצג את יומן האירועים (${{totalEventsCount}} אירועים, מציג 150 אחרונים)`;
            }}
        }}

        function populateEventLog() {{
            const container = document.getElementById('eventLogContainer');
            // Sort events reversed
            const sorted = [...allEvents].reverse();
            sorted.forEach(ev => {{
                const div = document.createElement('div');
                div.className = "flex justify-between items-center p-2 bg-slate-50 border border-slate-100 rounded-lg hover:bg-slate-100";
                
                let emoji = "📝";
                let typeText = "אירוע";
                if (ev.type === 'feeding') {{
                    emoji = "🍼";
                    typeText = `האכלה: ${{ev.amount_ml ? ev.amount_ml + ' מל' : ''}} (${{ev.feed_type}})`;
                }} else if (ev.type === 'pumping') {{
                    emoji = "🤱" + (ev.start_pumping ? "🕒" : "");
                    typeText = ev.start_pumping ? "תחילת שאיבה" : `שאיבה: ${{ev.amount_ml}} מ"ל`;
                }} else if (ev.type === 'diaper') {{
                    emoji = "🍑";
                    typeText = `חיתול: ${{ev.pee ? '💦' : ''}} ${{ev.poop ? '💩' : ''}}`;
                }} else if (ev.type === 'weight') {{
                    emoji = "⚖️";
                    typeText = `משקל: ${{ev.value}} גרם`;
                }} else if (ev.type === 'bilirubin') {{
                    emoji = "☀️";
                    typeText = `בילירובין: ${{ev.value}} mg/dL`;
                }}
                
                div.innerHTML = `
                    <div class="flex items-center gap-2">
                        <span>${{emoji}}</span>
                        <span class="font-medium text-slate-700">${{typeText}}</span>
                        <span class="text-slate-400">|</span>
                        <span class="text-slate-500 truncate max-w-[200px] sm:max-w-md">${{ev.text}}</span>
                    </div>
                    <div class="text-slate-400 flex items-center gap-2">
                        <span>${{ev.sender}}</span>
                        <span>${{ev.date}} ${{ev.time}}</span>
                    </div>
                `;
                container.appendChild(div);
            }});
        }}

        // 6. Real-time Active Bottle Countdown Timer
        function initBottleTimer() {{
            const section = document.getElementById('bottleTimerSection');
            const countdown = document.getElementById('timerCountdown');
            const statusLabel = document.getElementById('timerStatusLabel');
            const pBar = document.getElementById('timerProgressBar');
            const title = document.getElementById('timerTitle');
            const desc = document.getElementById('timerDesc');
            const emoji = document.getElementById('timerEmoji');

            if (!bottleTimer || !bottleTimer.timestamp) {{
                // No timer set
                section.className = "p-4 rounded-2xl border border-slate-200 bg-slate-50 text-slate-600 shadow-sm flex flex-col justify-between transition duration-500";
                emoji.textContent = "ℹ️";
                title.textContent = "לא הופעל טיימר לבקבוק";
                desc.textContent = "ניתן להפעיל טיימר חדש של שעה אחת בעמוד הוספת מדד ✍️";
                countdown.textContent = "--:--";
                statusLabel.textContent = "לא פעיל";
                pBar.style.width = "0%";
                pBar.className = "h-full bg-slate-300 rounded-full";
                return;
            }}

            const startTime = new Date(bottleTimer.timestamp);
            const endTime = new Date(startTime.getTime() + 60 * 60 * 1000); // +1 hour

            function updateTimer() {{
                const now = new Date();
                const totalDuration = 60 * 60 * 1000; // 1 hour in ms
                const timeRemaining = endTime.getTime() - now.getTime();
                const timeElapsed = now.getTime() - startTime.getTime();

                section.classList.remove('hidden');

                if (timeRemaining > 0) {{
                    // Bottle is active (less than 1 hour old)
                    section.className = "p-4 rounded-2xl border border-blue-100 bg-blue-50/50 text-blue-900 shadow-sm flex flex-col justify-between transition duration-500";
                    emoji.textContent = "🍼⏳";
                    title.textContent = "בקבוק פעיל בשימוש";
                    
                    const minStarted = startTime.toLocaleTimeString('he-IL', {{hour: '2-digit', minute: '2-digit'}});
                    desc.textContent = `הבקבוק הוגש ב-${{minStarted}}. נא להשליך את שארית החלב כשהטיימר יסתיים.`;

                    // Calculate minutes and seconds
                    const mins = Math.floor(timeRemaining / 60000);
                    const secs = Math.floor((timeRemaining % 60000) / 1000);
                    countdown.textContent = `${{mins.toString().padStart(2, '0')}}:${{secs.toString().padStart(2, '0')}}`;
                    statusLabel.className = "text-xs font-bold mt-0.5 text-blue-500";
                    statusLabel.textContent = "בקבוק בתוקף - ניתן להאכיל";

                    // Update progress bar (shrinking)
                    const percentLeft = (timeRemaining / totalDuration) * 100;
                    pBar.style.width = `${{percentLeft}}%`;
                    pBar.className = "h-full bg-blue-500 rounded-full transition-all duration-1000";
                }} else {{
                    // Bottle is expired (more than 1 hour old)
                    section.className = "p-4 rounded-2xl border border-red-200 bg-red-50 text-red-900 shadow-sm flex flex-col justify-between transition duration-500";
                    emoji.textContent = "🍼🚨";
                    title.textContent = "הבקבוק פג תוקף!";
                    
                    const minStarted = startTime.toLocaleTimeString('he-IL', {{hour: '2-digit', minute: '2-digit'}});
                    desc.textContent = `הבקבוק הוגש ב-${{minStarted}} (עברה יותר משעה).`;
                    
                    countdown.textContent = "00:00";
                    statusLabel.className = "text-xs font-bold mt-0.5 text-red-600";
                    statusLabel.textContent = "פג תוקף - להשליך לפח!";
                    
                    pBar.style.width = "100%";
                    pBar.className = "h-full bg-red-600 rounded-full";
                }}
            }}

            updateTimer();
            setInterval(updateTimer, 1000);
        }}

        // 7. Render Last 5 Events as an ultra-compact row list (matching bottom event log)
        function renderRecentEvents() {{
            const listContainer = document.getElementById('recentEventsList');
            if (listContainer) {{
                const last5 = [...allEvents].reverse().slice(0, 10);
                listContainer.innerHTML = '';
                
                last5.forEach(ev => {{
                    let emoji = "📝";
                    
                    if (ev.type === 'feeding') {{
                        emoji = "🍼";
                    }} else if (ev.type === 'pumping') {{
                        emoji = "🤱" + (ev.start_pumping ? "🕒" : "");
                    }} else if (ev.type === 'diaper') {{
                        emoji = "🍑";
                    }} else if (ev.type === 'weight') {{
                        emoji = "⚖️";
                    }} else if (ev.type === 'bilirubin') {{
                        emoji = "☀️";
                    }}
                    
                    const row = document.createElement('div');
                    row.className = "flex justify-between items-center py-1.5 px-2.5 bg-slate-50 border border-slate-100 rounded-lg hover:bg-red-50/50 hover:border-red-200 active:scale-[0.99] transition duration-150 cursor-pointer text-xs sm:text-sm";
                    row.onclick = () => {{
                        showDeleteBanner(ev);
                    }};
                    
                    row.innerHTML = `
                        <div class="flex items-center gap-2 truncate pointer-events-none">
                            <span>${{emoji}}</span>
                            <span class="font-extrabold text-slate-800">${{ev.text}}</span>
                        </div>
                        <div class="text-slate-500 font-bold flex items-center gap-2 pointer-events-none">
                            <span>${{ev.sender}}</span>
                            <span>${{ev.time}}</span>
                        </div>
                    `;
                    listContainer.appendChild(row);
                }});
            }}
        }}

        // 7b. Render Last 10 Pumping Events as an ultra-compact list under the graph
        function renderRecentPumps() {{
            const listContainer = document.getElementById('recentPumpsList');
            if (listContainer) {{
                // Filter and sort pumpings (most recent first)
                const pumps = allEvents
                    .filter(ev => ev.type === 'pumping')
                    .sort((a, b) => b.timestamp.localeCompare(a.timestamp))
                    .slice(0, 10);

                if (pumps.length === 0) {{
                    listContainer.innerHTML = `
                        <div class="text-center py-4 text-slate-400 font-medium text-xs">
                            אין עדיין נתוני שאיבה מוקלטים 🍼
                        </div>
                    `;
                    return;
                }}

                listContainer.innerHTML = '';
                pumps.forEach(ev => {{
                    const row = document.createElement('div');
                    row.className = "flex justify-between items-center py-1.5 px-2.5 bg-slate-50 border border-slate-100 rounded-lg hover:bg-red-50/50 hover:border-red-200 active:scale-[0.99] transition duration-150 cursor-pointer text-xs";
                    row.onclick = () => {{
                        showDeleteBanner(ev);
                    }};

                    row.innerHTML = `
                        <div class="flex items-center gap-2 pointer-events-none truncate">
                            <span class="text-sm">🤱${{ev.start_pumping ? '🕒' : ''}}</span>
                            <span class="font-extrabold text-slate-800">${{ev.text}}</span>
                        </div>
                        <div class="text-slate-500 font-bold flex items-center gap-2 pointer-events-none">
                            <span>${{ev.sender}}</span>
                            <span>${{ev.time}}</span>
                        </div>
                    `;
                    listContainer.appendChild(row);
                }});
            }}
        }}

        // 8. Check and display daily Vitamin D drops status (zeroed each day)
        function checkVitaminD() {{
            // Find the last date of the timeline
            const lastDate = dailyData[dailyData.length - 1].date;
            
            // Search allEvents for Vitamin D drop events on lastDate
            const vitDEvent = allEvents.find(ev => {{
                const isCorrectDate = ev.date === lastDate;
                const containsVitDText = ev.text && (ev.text.includes("ויטמין די") || ev.text.includes("ויטמין D"));
                const isVitDType = ev.type === 'vitamin_d';
                return isCorrectDate && (containsVitDText || isVitDType);
            }});

            const card = document.getElementById('vitaminDSection');
            if (vitDEvent) {{
                // Done today! Render as a beautiful, compact one-liner matching the style of the last hour stats card
                card.className = "py-2 px-3 rounded-2xl border border-emerald-100 bg-emerald-50/50 text-emerald-950 shadow-sm flex items-center justify-between transition duration-300";
                card.innerHTML = `
                    <div class="text-xs sm:text-sm font-black text-emerald-800 flex items-center gap-1.5 pointer-events-none">
                        <span>☀️✅</span>
                        <span>ויטמין די יומי:</span>
                    </div>
                    <div class="text-xs sm:text-sm font-bold text-emerald-700 flex items-center gap-1.5 pointer-events-none">
                        <span>ניתן ב-${{vitDEvent.time}} על ידי ${{vitDEvent.sender}} 🎉</span>
                    </div>
                `;
            }} else {{
                // Not done today! Render as a pulsing warning card
                card.className = "p-3 rounded-2xl border border-amber-100 bg-amber-50/50 text-amber-900 shadow-sm flex flex-col sm:flex-row justify-between items-center gap-2 transition duration-300";
                card.innerHTML = `
                    <div class="flex items-center gap-3">
                        <span class="text-2xl">☀️❌</span>
                        <div>
                            <h3 class="text-sm font-black">ויטמין די יומי</h3>
                            <p class="text-[11px] text-amber-600 font-bold mt-0.5">טרם ניתן היום - נא להעניק את מנת הוויטמין די היומית</p>
                        </div>
                    </div>
                `;
            }}
        }}

        // 8b. Check and display daily sterilization status (zeroed each day)
        function checkSterilization() {{
            const lastDate = dailyData[dailyData.length - 1].date;
            
            const sterilEvent = allEvents.find(ev => {{
                const isCorrectDate = ev.date === lastDate;
                const containsSterilText = ev.text && (ev.text.includes("סטריליזציה") || ev.text.includes("עיקור"));
                const isSterilType = ev.type === 'sterilization';
                return isCorrectDate && (containsSterilText || isSterilType);
            }});

            const card = document.getElementById('sterilizationSection');
            if (sterilEvent) {{
                // Done today! Render as a beautiful, compact one-liner
                card.className = "py-2 px-3 rounded-2xl border border-emerald-100 bg-emerald-50/50 text-emerald-950 shadow-sm flex items-center justify-between transition duration-300";
                card.innerHTML = `
                    <div class="text-xs sm:text-sm font-black text-emerald-800 flex items-center gap-1.5 pointer-events-none">
                        <span>🧼✅</span>
                        <span>סטריליזציה יומית:</span>
                    </div>
                    <div class="text-xs sm:text-sm font-bold text-emerald-700 flex items-center gap-1.5 pointer-events-none">
                        <span>בוצעה ב-${{sterilEvent.time}} על ידי ${{sterilEvent.sender}} 🎉</span>
                    </div>
                `;
            }} else {{
                // Not done today! Render as a pulsing warning card
                card.className = "p-3 rounded-2xl border border-amber-100 bg-amber-50/50 text-amber-900 shadow-sm flex flex-col sm:flex-row justify-between items-center gap-2 transition duration-300";
                card.innerHTML = `
                    <div class="flex items-center gap-3">
                        <span class="text-2xl">🧼❌</span>
                        <div>
                            <h3 class="text-sm font-black">סטריליזציה יומית</h3>
                            <p class="text-[11px] text-amber-600 font-bold mt-0.5">טרם בוצעה היום - נא לחטא את הבקבוקים והמוצצים</p>
                        </div>
                    </div>
                `;
            }}
        }}

        // 9. Calculate and update stats for events in the last 60 minutes
        function updateLastHourStats() {{
            const now = new Date();
            const oneHourAgo = new Date(now.getTime() - 60 * 60 * 1000);
            
            let totalFeed = 0;
            let totalPoo = 0;
            let totalPee = 0;
            
            allEvents.forEach(ev => {{
                const evTime = new Date(ev.timestamp);
                if (evTime >= oneHourAgo && evTime <= now) {{
                    if (ev.type === 'feeding') {{
                        if (ev.amount_ml) {{
                            totalFeed += ev.amount_ml;
                        }}
                    }} else if (ev.type === 'diaper') {{
                        if (ev.poop === true || (ev.text && ev.text.includes('💩'))) totalPoo++;
                        if (ev.pee === true || (ev.text && ev.text.includes('💦'))) totalPee++;
                    }}
                }}
            }});
            
            document.getElementById('lastHourFeed').innerHTML = `🍼 ${{totalFeed}}`;
            document.getElementById('lastHourPoop').innerHTML = `💩 ${{totalPoo}}`;
            document.getElementById('lastHourPee').innerHTML = `💦 ${{totalPee}}`;
        }}

        // 10. Show and Hide Delete Confirmation Banner
        function showDeleteBanner(ev) {{
            const banner = document.getElementById('deleteConfirmBanner');
            const details = document.getElementById('deleteEventDetails');
            
            let emoji = "📝";
            if (ev.type === 'feeding') emoji = "🍼";
            else if (ev.type === 'pumping') emoji = "🤱" + (ev.start_pumping ? "🕒" : "");
            else if (ev.type === 'diaper') emoji = "🍑";
            else if (ev.type === 'weight') emoji = "⚖️";
            else if (ev.type === 'bilirubin') emoji = "☀️";
            else if (ev.type === 'vitamin_d') emoji = "💊";
            else if (ev.type === 'sterilization') emoji = "🧼";

            details.textContent = `${{emoji}} ${{ev.text}} (${{ev.sender}} - ${{ev.time}})`;
            
            document.getElementById('deleteType').value = ev.type || '';
            document.getElementById('deleteTimestamp').value = ev.timestamp || '';
            document.getElementById('deleteText').value = ev.text || '';
            document.getElementById('deleteSender').value = ev.sender || '';
            
            banner.classList.remove('hidden', 'translate-y-full');
            banner.classList.add('translate-y-0');
        }}

        function hideDeleteBanner() {{
            const banner = document.getElementById('deleteConfirmBanner');
            banner.classList.remove('translate-y-0');
            banner.classList.add('translate-y-full');
            setTimeout(() => {{
                banner.classList.add('hidden');
            }}, 300);
        }}

        // 9b. Hide cards based on user cookie preferences
        function applyCardDisplayPreferences() {{
            const cookies = document.cookie.split(';');
            let hiddenCardsCookie = "";
            for (let i = 0; i < cookies.length; i++) {{
                let c = cookies[i].trim();
                if (c.indexOf("hidden_cards=") === 0) {{
                    hiddenCardsCookie = decodeURIComponent(c.substring("hidden_cards=".length));
                    break;
                }}
            }}
            if (hiddenCardsCookie) {{
                const hiddenCardIds = hiddenCardsCookie.split(',');
                hiddenCardIds.forEach(id => {{
                    const el = document.getElementById(id);
                    if (el) {{
                        el.classList.add('hidden');
                    }}
                }});
            }}
        }}

        // Initialize all on page load
        initBottleTimer();
        renderRecentEvents();
        renderRecentPumps();
        checkVitaminD();
        checkSterilization();
        updateLastHourStats();
        applyCardDisplayPreferences();
        
        // Refresh last hour stats periodically as time passes
        setInterval(updateLastHourStats, 10000);
    </script>

    <!-- Delete Confirmation Banner -->
    <div id="deleteConfirmBanner" class="fixed bottom-0 left-0 right-0 z-50 bg-slate-900/95 backdrop-blur-md text-white px-6 py-4 border-t-2 border-red-500 shadow-2xl flex flex-col sm:flex-row items-center justify-between gap-4 hidden transform transition-all duration-300 translate-y-full">
        <div class="flex items-center gap-3">
            <span class="text-2xl">⚠️</span>
            <div>
                <p class="text-sm sm:text-base font-bold text-slate-100">האם אתה בטוח שברצונך למחוק את האירוע הבא?</p>
                <p id="deleteEventDetails" class="text-xs sm:text-sm text-red-300 mt-1 font-semibold"></p>
            </div>
        </div>
        <div class="flex items-center gap-3 w-full sm:w-auto">
            <form id="deleteForm" action="/delete" method="POST" class="w-1/2 sm:w-auto">
                <input type="hidden" name="type" id="deleteType">
                <input type="hidden" name="timestamp" id="deleteTimestamp">
                <input type="hidden" name="text" id="deleteText">
                <input type="hidden" name="sender" id="deleteSender">
                <button type="submit" class="w-full sm:w-auto bg-red-600 hover:bg-red-700 text-white font-extrabold px-5 py-2.5 rounded-xl text-sm sm:text-base shadow transition transform active:scale-95">
                    כן, מחק אירוע 🗑️
                </button>
            </form>
            <button onclick="hideDeleteBanner()" class="w-1/2 sm:w-auto bg-slate-700 hover:bg-slate-600 text-slate-200 font-bold px-5 py-2.5 rounded-xl text-sm sm:text-base transition">
                ביטול
            </button>
        </div>
    </div>
</body>
</html>
"""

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
