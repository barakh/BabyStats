import http.server
import socketserver
import urllib.parse
import json
import os
import threading
from datetime import datetime
import generate_dashboard

class AppState:
    def __init__(self, base_dir=None, port=8000, data_dir=None):
        self.port = port
        self.base_dir = base_dir or os.path.dirname(os.path.abspath(__file__))
        self.data_dir = data_dir or os.path.join(self.base_dir, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        
        self.html_file_path = os.path.join(self.base_dir, "baby_status_analysis.html")
        self.feedings_manual = os.path.join(self.data_dir, "feedings_manual.json")
        self.diapers_manual = os.path.join(self.data_dir, "diapers_manual.json")
        self.measurements_manual = os.path.join(self.data_dir, "measurements_manual.json")
        self.vitamins_manual = os.path.join(self.data_dir, "vitamins_manual.json")
        self.sterilizations_manual = os.path.join(self.data_dir, "sterilizations_manual.json")
        self.pumpings_manual = os.path.join(self.data_dir, "pumpings_manual.json")
        self.bottle_timer_file = os.path.join(self.data_dir, "bottle_timer.json")
        
        # Thread-safe lock for concurrent file access
        self.file_lock = threading.Lock()

    def load_manual_json(self, path):
        with self.file_lock:
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        return json.load(f)
                except Exception:
                    return []
            return []

    def save_manual_json(self, path, data):
        with self.file_lock:
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

    def append_to_manual_json(self, path, entry):
        with self.file_lock:
            data = []
            if os.path.exists(path):
                try:
                    with open(path, 'r', encoding='utf-8') as f:
                        data = json.load(f)
                except Exception:
                    pass
            data.append(entry)
            with open(path, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=2)

class BabyStatusHandler(http.server.BaseHTTPRequestHandler):
    def do_GET(self):
        url_parsed = urllib.parse.urlparse(self.path)
        path = url_parsed.path

        if path == "/" or path == "/index.html" or path == "/status":
            # Force regeneration of dashboard before serving, to ensure it's always up to date
            try:
                with self.server.app_state.file_lock:
                    generate_dashboard.run_analysis(self.server.app_state)
            except Exception as e:
                print(f"Error regenerating dashboard: {e}")

            if os.path.exists(self.server.app_state.html_file_path):
                self.send_response(200)
                self.send_header("Content-Type", "text/html; charset=utf-8")
                self.end_headers()
                with open(self.server.app_state.html_file_path, 'rb') as f:
                    self.wfile.write(f.read())
            else:
                self.send_response(404)
                self.end_headers()
                self.wfile.write(b"HTML dashboard file not found. Please run generate_dashboard.py first.")

        elif path == "/add":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            
            # Serve the Add Measurement Page
            add_page_html = self.get_add_page_html()
            self.wfile.write(add_page_html.encode('utf-8'))
        elif path == "/settings":
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            
            # Serve the Settings Page
            settings_page_html = self.get_settings_page_html()
            self.wfile.write(settings_page_html.encode('utf-8'))
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def do_POST(self):
        url_parsed = urllib.parse.urlparse(self.path)
        path = url_parsed.path

        if path == "/delete":
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length).decode('utf-8')
            params = urllib.parse.parse_qs(post_data)

            ev_type = params.get('type', [''])[0]
            timestamp = params.get('timestamp', [''])[0]
            text = params.get('text', [''])[0]
            sender = params.get('sender', [''])[0]

            files_to_check = []
            if ev_type == 'feeding':
                files_to_check = [self.server.app_state.feedings_manual, os.path.join(self.server.app_state.data_dir, "feedings.json")]
            elif ev_type == 'pumping':
                files_to_check = [self.server.app_state.pumpings_manual]
            elif ev_type == 'diaper':
                files_to_check = [self.server.app_state.diapers_manual, os.path.join(self.server.app_state.data_dir, "diapers.json")]
            elif ev_type == 'weight' or ev_type == 'bilirubin':
                files_to_check = [self.server.app_state.measurements_manual, os.path.join(self.server.app_state.data_dir, "measurements.json")]
            elif ev_type == 'vitamin_d':
                files_to_check = [self.server.app_state.vitamins_manual]
            elif ev_type == 'sterilization':
                files_to_check = [self.server.app_state.sterilizations_manual]

            deleted_any = False
            with self.server.app_state.file_lock:
                for file_path in files_to_check:
                    if os.path.exists(file_path):
                        try:
                            with open(file_path, 'r', encoding='utf-8') as f:
                                data = json.load(f)
                            if isinstance(data, list):
                                original_len = len(data)
                                for i in range(len(data)):
                                    ev = data[i]
                                    if (ev.get('timestamp') == timestamp and 
                                        ev.get('sender') == sender and 
                                        ev.get('text') == text):
                                        data.pop(i)
                                        break
                                if len(data) < original_len:
                                    with open(file_path, 'w', encoding='utf-8') as f:
                                        json.dump(data, f, ensure_ascii=False, indent=2)
                                    deleted_any = True
                        except Exception as e:
                            print(f"Error deleting from {file_path}: {e}")

            if deleted_any:
                try:
                    generate_dashboard.run_analysis(self.server.app_state)
                    print(f"Deleted event and regenerated dashboard: {ev_type} at {timestamp}")
                except Exception as e:
                    print(f"Error regenerating dashboard on delete: {e}")

            self.send_response(303)
            self.send_header('Location', '/')
            self.end_headers()

        elif path == "/add" or path == "/add_measurement":
            content_length = int(self.headers['Content-Length'])
            post_data = self.rfile.read(content_length).decode('utf-8')
            params = urllib.parse.parse_qs(post_data)

            # Extract fields common to all events
            event_type = params.get('event_type', [''])[0]
            date_val = params.get('date', [datetime.now().strftime('%Y-%m-%d')])[0]
            time_val = params.get('time', [datetime.now().strftime('%H:%M')])[0]
            sender = params.get('sender', [''])[0]
            if sender == "Other":
                sender = params.get('sender_other', [''])[0] or "אחר"

            timestamp = f"{date_val}T{time_val}:00"

            # Create specific dict based on event type
            if event_type == "feeding":
                feed_type = params.get('feed_type', ['unspecified_bottle'])[0]
                amount_ml = params.get('amount_ml', [''])[0]
                duration_min = params.get('duration_min', [''])[0]

                amount_ml = int(amount_ml) if amount_ml else None
                duration_min = int(duration_min) if duration_min else None

                # Build Hebrew description text
                type_hebrew = {
                    'formula': 'תמ"ל 🍼',
                    'breast_milk': 'חלב אם שאוב 🥛',
                    'colostrum': 'קולוסטרום 🌟',
                    'breastfeeding': 'הנקה ישירה 🫶🏻',
                    'unspecified_bottle': 'בקבוק כללי 🍼'
                }.get(feed_type, 'האכלה')

                desc = f"האכלה: "
                if feed_type == "breastfeeding":
                    desc += f"הנקה ישירה"
                    if duration_min:
                        desc += f" של {duration_min} דק'"
                else:
                    desc += f"{amount_ml} מ\"ל"
                    if feed_type != "unspecified_bottle":
                        desc += f" ({type_hebrew})"

                entry = {
                    'type': 'feeding',
                    'timestamp': timestamp,
                    'date': date_val,
                    'time': time_val,
                    'feed_type': feed_type,
                    'amount_ml': amount_ml,
                    'duration_min': duration_min,
                    'sender': sender,
                    'text': desc
                }
                self.server.app_state.append_to_manual_json(self.server.app_state.feedings_manual, entry)

                # Check if we should also start a new bottle timer
                if 'start_bottle_timer' in params:
                    timer_entry = {
                        'timestamp': timestamp
                    }
                    self.server.app_state.save_manual_json(self.server.app_state.bottle_timer_file, timer_entry)

            elif event_type == "diaper":
                pee = 'pee' in params
                poop = 'poop' in params
                details = params.get('details', [''])[0]

                desc = "חיתול: "
                parts = []
                if pee: parts.append("💦 פיפי")
                if poop: parts.append("💩 קקי")
                desc += " + ".join(parts) if parts else "החלפה נקייה"
                if details:
                    desc += f" ({details})"

                entry = {
                    'type': 'diaper',
                    'timestamp': timestamp,
                    'date': date_val,
                    'time': time_val,
                    'pee': pee,
                    'poop': poop,
                    'details': desc,
                    'sender': sender,
                    'text': desc
                }
                self.server.app_state.append_to_manual_json(self.server.app_state.diapers_manual, entry)

            elif event_type == "weight":
                weight_val = params.get('weight_g', [''])[0]
                if weight_val:
                    weight_val = int(weight_val)
                    desc = f"משקל בפועל: {weight_val} גרם"
                    entry = {
                        'type': 'weight',
                        'timestamp': timestamp,
                        'date': date_val,
                        'time': time_val,
                        'value': weight_val,
                        'unit': 'g',
                        'sender': sender,
                        'text': desc
                    }
                    self.server.app_state.append_to_manual_json(self.server.app_state.measurements_manual, entry)

            elif event_type == "bilirubin":
                bili_val = params.get('bilirubin_val', [''])[0]
                if bili_val:
                    bili_val = float(bili_val)
                    desc = f"בילירובין: {bili_val} mg/dL"
                    entry = {
                        'type': 'bilirubin',
                        'timestamp': timestamp,
                        'date': date_val,
                        'time': time_val,
                        'value': bili_val,
                        'sender': sender,
                        'text': desc
                    }
                    self.server.app_state.append_to_manual_json(self.server.app_state.measurements_manual, entry)

            elif event_type == "new_bottle":
                # Save only the timestamp since a new bottle was introduced
                entry = {
                    'timestamp': timestamp
                }
                self.server.app_state.save_manual_json(self.server.app_state.bottle_timer_file, entry)

            elif event_type == "vitamin_d":
                desc = "ויטמין די ☀️ (ניתן בהצלחה)"
                entry = {
                    'type': 'vitamin_d',
                    'timestamp': timestamp,
                    'date': date_val,
                    'time': time_val,
                    'sender': sender,
                    'text': desc
                }
                self.server.app_state.append_to_manual_json(self.server.app_state.vitamins_manual, entry)

            elif event_type == "sterilization":
                desc = "סטריליזציה יומית 🧼 (בוצע בהצלחה)"
                entry = {
                    'type': 'sterilization',
                    'timestamp': timestamp,
                    'date': date_val,
                    'time': time_val,
                    'sender': sender,
                    'text': desc
                }
                self.server.app_state.append_to_manual_json(self.server.app_state.sterilizations_manual, entry)

            elif event_type == "pumping":
                pumping_breast = params.get('pumping_breast', ['both'])[0]
                start_pumping = 'start_pumping' in params
                pumping_comments = params.get('pumping_comments', [''])[0].strip()
                
                if start_pumping:
                    amount_ml = None
                else:
                    amount_ml = params.get('pumping_amount_ml', [''])[0]
                    amount_ml = int(amount_ml) if amount_ml else 0
                
                breast_hebrew = {
                    'both': 'שני הצדדים 🤱',
                    'left': 'שמאל 👈',
                    'right': 'ימין 👉'
                }.get(pumping_breast, 'שני הצדדים')
                
                if start_pumping:
                    desc = f"תחילת שאיבה ({breast_hebrew})"
                else:
                    desc = f"שאיבה: {amount_ml} מ\"ל ({breast_hebrew})"
                
                if pumping_comments:
                    desc += f" - {pumping_comments}"
                
                entry = {
                    'type': 'pumping',
                    'timestamp': timestamp,
                    'date': date_val,
                    'time': time_val,
                    'pumping_breast': pumping_breast,
                    'amount_ml': amount_ml,
                    'start_pumping': start_pumping,
                    'comments': pumping_comments,
                    'sender': sender,
                    'text': desc
                }
                self.server.app_state.append_to_manual_json(self.server.app_state.pumpings_manual, entry)

            # Instantly regenerate dashboard so they see the change immediately
            try:
                with self.server.app_state.file_lock:
                    generate_dashboard.run_analysis(self.server.app_state)
                print("Dashboard updated successfully after manual entry.")
            except Exception as e:
                print(f"Error regenerating dashboard: {e}")

            # Send 303 Redirect to Status page
            self.send_response(303)
            self.send_header('Location', '/')
            self.end_headers()
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def get_add_page_html(self):
        now = datetime.now()
        curr_date = now.strftime('%Y-%m-%d')
        curr_time = now.strftime('%H:%M')

        return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>הוספת מדד חדש - בייבי סנואו ❄️✍️</title>
    <!-- Tailwind CSS CDN -->
    <script src="https://cdn.tailwindcss.com"></script>
    <!-- Google Fonts: Heebo -->
    <link href="https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;500;700;900&display=swap" rel="stylesheet">
    <style>
        body {{
            font-family: 'Heebo', sans-serif;
            background-color: #f1f5f9;
        }}
        .tab-btn.active {{
            background-color: #3b82f6;
            color: white;
            box-shadow: 0 4px 6px -1px rgba(59, 130, 246, 0.3);
        }}
    </style>
</head>
<body class="text-slate-800 min-h-screen flex flex-col justify-between">

    <!-- Header Section -->
    <header class="bg-gradient-to-r from-blue-500 to-indigo-600 text-white shadow-lg py-2.5 px-4 rounded-b-xl">
        <div class="max-w-xl mx-auto flex justify-between items-center">
            <div class="flex items-center gap-2">
                <span class="text-3xl">❄️✍️</span>
                <div>
                    <h1 class="text-3xl font-black">הוספת מדד - בייבי סנואו</h1>
                    <p class="text-base text-blue-100">הוספת נתונים חדשים ישירות ללוח הבקרה</p>
                </div>
            </div>
            <a href="/" class="bg-white/15 text-white hover:bg-white/25 px-3 py-1.5 rounded-lg text-base font-black transition flex items-center gap-1 border border-white/10">
                ↩️ חזרה לדוח
            </a>
        </div>
    </header>

    <!-- Form Container -->
    <main class="max-w-xl w-full mx-auto px-4 py-2 flex-grow">
        <div class="bg-white rounded-xl p-3 shadow-xl border border-slate-100">
            
            <!-- Type Tabs Selector -->
            <div class="grid grid-cols-4 sm:grid-cols-8 gap-1 mb-2 bg-slate-100 p-0.5 rounded-xl">
                <button type="button" onclick="switchTab('feeding')" id="tab-feeding" class="tab-btn active py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>🍼</span> האכלה
                </button>
                <button type="button" onclick="switchTab('diaper')" id="tab-diaper" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>🍑</span> חיתול
                </button>
                <button type="button" onclick="switchTab('new_bottle')" id="tab-new_bottle" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>⏳</span> בקבוק חדש
                </button>
                <button type="button" onclick="switchTab('vitamin_d')" id="tab-vitamin_d" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>💊</span> ויטמין די
                </button>
                <button type="button" onclick="switchTab('pumping')" id="tab-pumping" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>🤱</span> שאיבה
                </button>
                <button type="button" onclick="switchTab('sterilization')" id="tab-sterilization" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>🧼</span> סטריליזציה
                </button>
                <button type="button" onclick="switchTab('weight')" id="tab-weight" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>⚖️</span> משקל
                </button>
                <button type="button" onclick="switchTab('bilirubin')" id="tab-bilirubin" class="tab-btn py-1.5 rounded-lg text-xs sm:text-sm font-black text-slate-600 transition flex flex-col items-center gap-1">
                    <span>☀️</span> בילירובין
                </button>
            </div>

            <!-- Single Form -->
            <form action="/add" method="POST" onsubmit="saveSenderCookie(); saveFeedTypeCookie();" class="space-y-3">
                <!-- Hidden Field to pass active event_type -->
                <input type="hidden" name="event_type" id="event_type" value="feeding">

                <!-- 1. Metadata Fields (Common for all) -->
                <div class="grid grid-cols-1 sm:grid-cols-3 gap-2 p-2 bg-slate-50 rounded-xl border border-slate-100">
                    <div class="grid grid-cols-2 gap-2 col-span-1 sm:col-span-2">
                        <div>
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="date">תאריך</label>
                            <input type="date" name="date" id="date" value="{curr_date}" required class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                        </div>
                        <div>
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="time">שעה</label>
                            <input type="time" name="time" id="time" value="{curr_time}" required class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                        </div>
                    </div>
                    <div>
                        <label class="block text-base font-black text-slate-700 mb-0.5" for="sender">הורה מדווח</label>
                        <select name="sender" id="sender" onchange="toggleSenderOther()" required class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                            <option value="Barak">Barak ⚡️</option>
                            <option value="תמר Wonder Woman">תמר Wonder Woman 🦸‍♀️</option>
                            <option value="Other">אחר...</option>
                        </select>
                        <input type="text" name="sender_other" id="sender_other" oninput="saveSenderCookie()" placeholder="שם המדווח" class="hidden mt-1.5 w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                    </div>
                </div>

                <!-- 2. Feeding Specific Section -->
                <div id="section-feeding" class="form-section space-y-2.5">
                    <h3 class="text-lg font-black text-blue-600 border-b border-blue-50 pb-0.5">🍼 פרטי האכלה</h3>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <div>
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="feed_type">סוג האכלה</label>
                            <select name="feed_type" id="feed_type" onchange="toggleFeedingFields(); saveFeedTypeCookie();" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                                <option value="breast_milk">חלב אם שאוב 🥛</option>
                                <option value="formula">תמ"ל (נוטרילון/סימילאק מפורק) 🍼</option>
                                <option value="colostrum">קולוסטרום 🌟</option>
                                <option value="breastfeeding">הנקה ישירה (ציצי) 🫶🏻</option>
                                <option value="unspecified_bottle">בקבוק כללי (סוג לא מצוין) 🍼</option>
                            </select>
                        </div>
                        <div id="field-amount_ml">
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="amount_ml">כמות (מ"ל / cc)</label>
                            <input type="number" name="amount_ml" id="amount_ml" placeholder="לדוגמה: 30" min="1" max="150" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                            
                            <!-- Quick Qty Buttons -->
                            <div class="mt-1 grid grid-cols-5 gap-1">
                                <button type="button" onclick="setAmount(10)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">10</button>
                                <button type="button" onclick="setAmount(20)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">20</button>
                                <button type="button" onclick="setAmount(30)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">30</button>
                                <button type="button" onclick="setAmount(40)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">40</button>
                                <button type="button" onclick="setAmount(50)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">50</button>
                                <button type="button" onclick="setAmount(60)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">60</button>
                                <button type="button" onclick="setAmount(70)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">70</button>
                                <button type="button" onclick="setAmount(80)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">80</button>
                                <button type="button" onclick="setAmount(90)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">90</button>
                                <button type="button" onclick="setAmount(100)" class="qty-btn py-1 rounded-md bg-slate-100 hover:bg-blue-100 text-slate-850 hover:text-blue-900 text-sm font-black transition">100</button>
                            </div>
                        </div>
                        <div id="field-duration_min" class="hidden">
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="duration_min">משך הנקה (בדקות)</label>
                            <input type="number" name="duration_min" id="duration_min" placeholder="לדוגמה: 15" min="1" max="120" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                        </div>
                    </div>

                    <!-- Start Bottle Timer Checkbox -->
                    <div id="field-start_bottle_timer" class="p-2 bg-blue-50/50 border border-blue-100 rounded-xl flex items-center justify-between mt-2">
                        <label class="flex items-center gap-2.5 cursor-pointer select-none">
                            <input type="checkbox" name="start_bottle_timer" id="start_bottle_timer" class="w-5 h-5 rounded-md text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-base font-black text-slate-700 block">הפעל טיימר בקבוק חדש במקביל ⏱️</span>
                                <span class="text-sm text-slate-600 block mt-0.5">יתחיל ספירה לאחור של שעה אחת לבקבוק זה בלוח הבקרה</span>
                            </div>
                        </label>
                    </div>
                </div>

                <!-- 2b. Pumping Specific Section -->
                <div id="section-pumping" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-pink-600 border-b border-pink-50 pb-0.5">🤱 פרטי שאיבה</h3>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-2">
                        <div class="p-2.5 bg-pink-50/50 border border-pink-100 rounded-xl flex items-center justify-between">
                            <label class="flex items-center gap-2.5 cursor-pointer select-none">
                                <input type="checkbox" name="start_pumping" id="start_pumping" class="w-5 h-5 rounded-md text-pink-500 focus:ring-pink-500">
                                <div>
                                    <span class="text-base font-black text-slate-700 block">תחילת שאיבה 🕒</span>
                                </div>
                            </label>
                        </div>
                        <div>
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="pumping_breast">צד שואב</label>
                            <select name="pumping_breast" id="pumping_breast" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                                <option value="both">שני הצדדים (Both) 🤱</option>
                                <option value="left">שמאל (Left) 👈</option>
                                <option value="right">ימין (Right) 👉</option>
                            </select>
                        </div>
                        <div id="field-pumping_amount">
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="pumping_amount_ml">כמות שאיבה (מ"ל / cc)</label>
                            <input type="number" name="pumping_amount_ml" id="pumping_amount_ml" placeholder="לדוגמה: 60" min="1" max="300" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                            
                            <!-- Quick Qty Buttons for Pumping -->
                            <div class="mt-1 grid grid-cols-5 gap-1">
                                <button type="button" onclick="setPumpingAmount(20)" class="pumping-qty-btn py-1 rounded-md bg-slate-100 hover:bg-pink-100 text-slate-850 hover:text-pink-900 text-sm font-black transition">20</button>
                                <button type="button" onclick="setPumpingAmount(40)" class="pumping-qty-btn py-1 rounded-md bg-slate-100 hover:bg-pink-100 text-slate-850 hover:text-pink-900 text-sm font-black transition">40</button>
                                <button type="button" onclick="setPumpingAmount(60)" class="pumping-qty-btn py-1 rounded-md bg-slate-100 hover:bg-pink-100 text-slate-850 hover:text-pink-900 text-sm font-black transition">60</button>
                                <button type="button" onclick="setPumpingAmount(80)" class="pumping-qty-btn py-1 rounded-md bg-slate-100 hover:bg-pink-100 text-slate-850 hover:text-pink-900 text-sm font-black transition">80</button>
                                <button type="button" onclick="setPumpingAmount(100)" class="pumping-qty-btn py-1 rounded-md bg-slate-100 hover:bg-pink-100 text-slate-850 hover:text-pink-900 text-sm font-black transition">100</button>
                            </div>
                        </div>
                    </div>

                    <!-- Pumping Checkbox and Comments -->
                    <div class="grid grid-cols-1 gap-2.5 mt-3">
                        <div>
                            <label class="block text-base font-black text-slate-700 mb-0.5" for="pumping_comments">הערות שאיבה</label>
                            <input type="text" name="pumping_comments" id="pumping_comments" placeholder="הערות מיוחדות (למשל: שאיבת בוקר, יצא בקלות...)" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1.5 text-base focus:outline-none focus:ring-2 focus:ring-pink-500 font-bold">
                        </div>
                    </div>
                </div>

                <!-- 3. Diaper Specific Section -->
                <div id="section-diaper" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-orange-600 border-b border-orange-50 pb-0.5">🍑 פרטי חיתול</h3>
                    <div class="grid grid-cols-2 gap-2 p-2 bg-orange-500/5 rounded-xl border border-orange-100">
                        <label class="flex items-center gap-2.5 p-1.5 bg-white border border-slate-200 rounded-lg cursor-pointer hover:border-orange-500 transition shadow-sm">
                            <input type="checkbox" name="pee" id="pee" checked class="w-6 h-6 rounded-md text-blue-500 focus:ring-blue-500">
                            <span class="text-lg font-black text-slate-700">💦 פיפי</span>
                        </label>
                        <label class="flex items-center gap-2.5 p-1.5 bg-white border border-slate-200 rounded-lg cursor-pointer hover:border-orange-500 transition shadow-sm">
                            <input type="checkbox" name="poop" id="poop" class="w-6 h-6 rounded-md text-amber-700 focus:ring-amber-500">
                            <span class="text-lg font-black text-slate-700">💩 קקי</span>
                        </label>
                    </div>
                    <div>
                        <label class="block text-base font-black text-slate-700 mb-0.5" for="details">הערות / צבע / תיאור</label>
                        <input type="text" name="details" id="details" placeholder="לדוגמה: קקי גדול חרדלי, הרבה פוקים" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                    </div>
                </div>

                <!-- 4. Weight Specific Section -->
                <div id="section-weight" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-emerald-600 border-b border-emerald-50 pb-0.5">⚖️ פרטי משקל</h3>
                    <div>
                        <label class="block text-base font-black text-slate-700 mb-0.5" for="weight_g">משקל בגרמים (g)</label>
                        <input type="number" name="weight_g" id="weight_g" placeholder="לדוגמה: 2950" min="2000" max="5000" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                        <span class="text-sm text-slate-600 mt-0.5 block font-bold">הזן את המשקל המדויק כפי שנמדד (למשל 2950 עבור 2.95 ק"ג)</span>
                    </div>
                </div>

                <!-- 5. Bilirubin Specific Section -->
                <div id="section-bilirubin" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-violet-600 border-b border-violet-50 pb-0.5">☀️ רמת בילירובין</h3>
                    <div>
                        <label class="block text-base font-black text-slate-700 mb-0.5" for="bilirubin_val">רמת בילירובין (mg/dL)</label>
                        <input type="number" step="0.1" name="bilirubin_val" id="bilirubin_val" placeholder="לדוגמה: 11.5" min="1" max="25" class="w-full bg-white border border-slate-200 rounded-lg px-2 py-1 text-lg focus:outline-none focus:ring-2 focus:ring-blue-500 font-bold">
                    </div>
                </div>

                <!-- 6. New Bottle Specific Section -->
                <div id="section-new_bottle" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-indigo-600 border-b border-indigo-50 pb-0.5">🧴 התחלת בקבוק חדש</h3>
                    <p class="text-base text-slate-700 leading-relaxed font-black">
                        בקבוק שהוכן (או שחומם לתינוק) והתינוק החל לאכול ממנו, תקף ל<strong>שעה אחת בלבד</strong> עקב הצטברות חיידקים. 
                        לחיצה על כפתור השמירה למטה תתחיל טיימר ספירה לאחור של שעה אחת שיוצג בלוח הבקרה הראשי.
                    </p>
                    <div class="p-2 bg-indigo-50 border border-indigo-100 rounded-xl flex items-center justify-between">
                        <span class="text-base font-black text-indigo-850">הפעלת טיימר ספירה לאחור לשעה</span>
                        <span class="text-sm text-indigo-500 font-black">תוקף: 1 שעה</span>
                    </div>
                </div>

                <!-- 7. Vitamin D Specific Section -->
                <div id="section-vitamin_d" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-amber-600 border-b border-amber-50 pb-0.5">☀️ ויטמין די</h3>
                    <p class="text-base text-slate-700 leading-relaxed font-black">
                        יש לתת לתינוק מנת טיפות ויטמין די (ויטמין D3) פעם אחת ביום בהתאם להנחיות טיפת חלב.
                    </p>
                    <div class="p-2 bg-amber-50 border border-amber-100 rounded-xl flex items-center justify-between">
                        <span class="text-base font-black text-amber-850">רישום מנת ויטמין די ליום זה</span>
                        <span class="text-sm text-amber-500 font-black">מנה: 1 מנה יומית</span>
                    </div>
                </div>

                <!-- 8. Sterilization Specific Section -->
                <div id="section-sterilization" class="form-section hidden space-y-2.5">
                    <h3 class="text-lg font-black text-teal-600 border-b border-teal-50 pb-0.5">🧼 סטריליזציה יומית</h3>
                    <p class="text-base text-slate-700 leading-relaxed font-black">
                        יש לבצע סטריליזציה לבקבוקים, מוצצים וחלקי משאבה פעם אחת ביום לשמירה על היגיינה מרבית.
                    </p>
                    <div class="p-2 bg-teal-50 border border-teal-100 rounded-xl flex items-center justify-between">
                        <span class="text-base font-black text-teal-850">רישום ביצוע סטריליזציה ליום זה</span>
                        <span class="text-sm text-teal-500 font-black">מנה: בוצע 🧼</span>
                    </div>
                </div>

                <!-- Submit Button -->
                <button type="submit" class="w-full bg-gradient-to-r from-blue-500 to-indigo-600 hover:from-blue-600 hover:to-indigo-700 text-white font-black py-2.5 px-4 rounded-lg shadow-lg hover:shadow-xl transition transform active:scale-[0.98] text-xl flex justify-center items-center gap-2">
                    <span>💾</span> שמירה ועדכון הדוח
                </button>
            </form>
        </div>
    </main>

    <!-- Footer -->
    <footer class="text-center py-6 text-xs text-slate-400">
        בייבי סנואו ❄️ מעקב מדדים קל ונוח להורים
    </footer>

    <!-- Tab Logic Script -->
    <script>
        function switchTab(tabName) {{
            // Update hidden input
            document.getElementById('event_type').value = tabName;

            // Highlight active button
            document.querySelectorAll('.tab-btn').forEach(btn => {{
                btn.classList.remove('active');
            }});
            document.getElementById('tab-' + tabName).classList.add('active');

            // Hide/Show sections
            document.querySelectorAll('.form-section').forEach(sect => {{
                sect.classList.add('hidden');
            }});
            document.getElementById('section-' + tabName).classList.remove('hidden');

            // Toggle specific requirements
            if (tabName === 'feeding') {{
                toggleFeedingFields();
                document.getElementById('pumping_amount_ml').required = false;
            }} else if (tabName === 'pumping') {{
                const isStartPumping = document.getElementById('start_pumping').checked;
                document.getElementById('pumping_amount_ml').required = !isStartPumping;
                document.getElementById('weight_g').required = false;
                document.getElementById('bilirubin_val').required = false;
                document.getElementById('amount_ml').required = false;
            }} else if (tabName === 'weight') {{
                document.getElementById('weight_g').required = true;
                document.getElementById('pumping_amount_ml').required = false;
                document.getElementById('bilirubin_val').required = false;
                document.getElementById('amount_ml').required = false;
            }} else if (tabName === 'bilirubin') {{
                document.getElementById('weight_g').required = false;
                document.getElementById('pumping_amount_ml').required = false;
                document.getElementById('bilirubin_val').required = true;
                document.getElementById('amount_ml').required = false;
            }} else {{
                document.getElementById('weight_g').required = false;
                document.getElementById('pumping_amount_ml').required = false;
                document.getElementById('bilirubin_val').required = false;
                document.getElementById('amount_ml').required = false;
            }}
        }}

        function toggleFeedingFields() {{
            const feedType = document.getElementById('feed_type').value;
            const amtField = document.getElementById('field-amount_ml');
            const durField = document.getElementById('field-duration_min');
            const timerField = document.getElementById('field-start_bottle_timer');

            if (feedType === 'breastfeeding') {{
                amtField.classList.add('hidden');
                durField.classList.remove('hidden');
                timerField.classList.add('hidden');
                document.getElementById('amount_ml').required = false;
                document.getElementById('start_bottle_timer').checked = false;
            }} else {{
                amtField.classList.remove('hidden');
                durField.classList.add('hidden');
                timerField.classList.remove('hidden');
                document.getElementById('amount_ml').required = true;
            }}
        }}

        function toggleSenderOther() {{
            const sender = document.getElementById('sender').value;
            const otherInput = document.getElementById('sender_other');
            if (sender === 'Other') {{
                otherInput.classList.remove('hidden');
                otherInput.required = true;
            }} else {{
                otherInput.classList.add('hidden');
                otherInput.required = false;
            }}
            saveSenderCookie();
        }}

        function saveSenderCookie() {{
            const senderSelect = document.getElementById('sender').value;
            let finalSender = senderSelect;
            if (senderSelect === 'Other') {{
                finalSender = document.getElementById('sender_other').value;
            }}
            document.cookie = "sender=" + encodeURIComponent(finalSender) + ";max-age=31536000;path=/";
        }}

        function loadSenderCookie() {{
            const name = "sender=";
            const decodedCookie = decodeURIComponent(document.cookie);
            const ca = decodedCookie.split(';');
            let savedSender = "";
            for (let i = 0; i < ca.length; i++) {{
                let c = ca[i].trim();
                if (c.indexOf(name) == 0) {{
                    savedSender = c.substring(name.length, c.length);
                    break;
                }}
            }}
            if (savedSender) {{
                const senderSelect = document.getElementById('sender');
                const otherInput = document.getElementById('sender_other');
                if (savedSender === 'Barak' || savedSender === 'תמר Wonder Woman') {{
                    senderSelect.value = savedSender;
                }} else {{
                    senderSelect.value = 'Other';
                    otherInput.value = savedSender;
                }}
                toggleSenderOther();
            }}
        }}

        function saveFeedTypeCookie() {{
            const feedType = document.getElementById('feed_type').value;
            document.cookie = "feed_type=" + encodeURIComponent(feedType) + ";max-age=31536000;path=/";
        }}

        // Load feed type from cookie on page load
        function loadFeedTypeCookie() {{
            const name = "feed_type=";
            const decodedCookie = decodeURIComponent(document.cookie);
            const ca = decodedCookie.split(';');
            let savedType = "";
            for (let i = 0; i < ca.length; i++) {{
                let c = ca[i].trim();
                if (c.indexOf(name) == 0) {{
                    savedType = c.substring(name.length, c.length);
                    break;
                }}
            }}
            if (savedType) {{
                document.getElementById('feed_type').value = savedType;
            }}
        }}

        function setAmount(val) {{
            const input = document.getElementById('amount_ml');
            input.value = val;
            updateAmountBtnHighlights(val);
        }}

        function updateAmountBtnHighlights(currentVal) {{
            document.querySelectorAll('.qty-btn').forEach(btn => {{
                if (parseInt(btn.textContent) === currentVal) {{
                    btn.classList.add('bg-blue-500', 'text-white');
                    btn.classList.remove('bg-slate-100', 'text-slate-700');
                }} else {{
                    btn.classList.add('bg-slate-100', 'text-slate-700');
                    btn.classList.remove('bg-blue-500', 'text-white');
                }}
            }});
        }}

        // Listen to manual input changes to sync highlights
        document.getElementById('amount_ml').addEventListener('input', function() {{
            const val = parseInt(this.value);
            updateAmountBtnHighlights(val);
        }});

        function setPumpingAmount(val) {{
            const input = document.getElementById('pumping_amount_ml');
            input.value = val;
            updatePumpingAmountBtnHighlights(val);
        }}

        function updatePumpingAmountBtnHighlights(currentVal) {{
            document.querySelectorAll('.pumping-qty-btn').forEach(btn => {{
                if (parseInt(btn.textContent) === currentVal) {{
                    btn.classList.add('bg-pink-500', 'text-white');
                    btn.classList.remove('bg-slate-100', 'text-slate-700');
                }} else {{
                    btn.classList.add('bg-slate-100', 'text-slate-700');
                    btn.classList.remove('bg-pink-500', 'text-white');
                }}
            }});
        }}

        // Listen to manual input changes to sync highlights for pumping
        document.getElementById('pumping_amount_ml').addEventListener('input', function() {{
            const val = parseInt(this.value);
            updatePumpingAmountBtnHighlights(val);
        }});

        // Listen to start_pumping changes to toggle amount field visibility and required status
        document.getElementById('start_pumping').addEventListener('change', function() {{
            const amountDiv = document.getElementById('field-pumping_amount');
            if (this.checked) {{
                amountDiv.classList.add('hidden');
                document.getElementById('pumping_amount_ml').required = false;
                document.getElementById('pumping_amount_ml').value = '';
            }} else {{
                amountDiv.classList.remove('hidden');
                if (document.getElementById('event_type').value === 'pumping') {{
                    document.getElementById('pumping_amount_ml').required = true;
                }}
            }}
        }});

        // Run on load
        loadSenderCookie();
        loadFeedTypeCookie();
        toggleFeedingFields();
    </script>
</body>
</html>
"""

    def get_settings_page_html(self):
        return f"""<!DOCTYPE html>
<html lang="he" dir="rtl">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>הגדרות תצוגה - בייבי סנואו ⚙️</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <link href="https://fonts.googleapis.com/css2?family=Heebo:wght@300;400;500;700;900&display=swap" rel="stylesheet">
    <style>
        body {{
            font-family: 'Heebo', sans-serif;
            background-color: #f1f5f9;
        }}
    </style>
</head>
<body class="text-slate-800 min-h-screen flex flex-col justify-between">

    <!-- Header Section -->
    <header class="bg-gradient-to-r from-blue-500 to-indigo-600 text-white shadow-lg py-3 px-4 rounded-b-xl">
        <div class="max-w-xl mx-auto flex justify-between items-center">
            <div class="flex items-center gap-2">
                <span class="text-3xl">⚙️</span>
                <div>
                    <h1 class="text-2xl font-black">הגדרות תצוגה</h1>
                    <p class="text-sm text-blue-100">התאם אישית והסתר כל כרטיס בלוח הבקרה</p>
                </div>
            </div>
            <a href="/" class="bg-white/15 text-white hover:bg-white/25 px-3 py-1.5 rounded-lg text-sm font-bold transition flex items-center gap-1 border border-white/10">
                ↩️ חזרה
            </a>
        </div>
    </header>

    <!-- Main Content -->
    <main class="max-w-xl w-full mx-auto px-4 py-6 flex-grow">
        <div class="bg-white rounded-2xl p-6 shadow-xl border border-slate-100">
            <h2 class="text-lg font-black text-slate-800 mb-2 border-b border-slate-150 pb-2">📋 הגדרות הסתרת כרטיסים</h2>
            <form onsubmit="saveDisplayPreferences(event)" class="space-y-6">
                <p class="text-xs text-slate-500 leading-relaxed mb-4 font-bold text-center">
                    סמן את הכרטיסים שברצונך **להסתיר** מלוח הבקרה. כרטיסים לא מסומנים יוצגו כרגיל.
                </p>

                <!-- Category 1: Status & Alerts -->
                <div>
                    <h3 class="text-sm font-black text-blue-600 mb-2.5 flex items-center gap-1">⏰ סטטוס, יומן והתרעות מהירות</h3>
                    <div class="space-y-2">
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-bottleTimerSection" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">⏱️ טיימר בקבוק פעיל</span>
                                <span class="text-[11px] text-slate-500 block">ספירה לאחור לבקבוק האחרון שהוגש</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-lastHourCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🕒 סטטיסטיקות שעה אחרונה</span>
                                <span class="text-[11px] text-slate-500 block">הזנות וחיתולים ב-60 הדקות האחרונות</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-recentEventsCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📋 10 האירועים האחרונים ביומן</span>
                                <span class="text-[11px] text-slate-500 block">רשימת 10 הדיווחים האחרונים בראש הדף</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-vitaminDSection" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">☀️ התראת ויטמין די יומי</span>
                                <span class="text-[11px] text-slate-500 block">התרעה יומית צבעונית למתן ויטמין די</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-sterilizationSection" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🧼 התראת סטריליזציה יומית</span>
                                <span class="text-[11px] text-slate-500 block">התרעה יומית לחיטוי בקבוקים וציוד</span>
                            </div>
                        </label>
                    </div>
                </div>

                <!-- Category 2: Summary Cards -->
                <div>
                    <h3 class="text-sm font-black text-emerald-600 mb-2.5 flex items-center gap-1">📊 כרטיסי מדדים וסיכומים</h3>
                    <div class="space-y-2">
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-feedingSummaryCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🍼 סיכום נפח האכלות מבקבוק</span>
                                <span class="text-[11px] text-slate-500 block">סך האכלות בליטרים וממוצע לבקבוק</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-diaperSummaryCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🍑 סיכום החלפות חיתולים</span>
                                <span class="text-[11px] text-slate-500 block">סך החלפות, כמות פיפי וקקי וממוצע יומטי</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-weightSummaryCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">⚖️ סיכום משקל וגדילה</span>
                                <span class="text-[11px] text-slate-500 block">משקל נוכחי בפועל, משקל מוערך וקצב עלייה</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-jaundiceSummaryCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🟡 סיכום סטטוס צהבת (בילירובין)</span>
                                <span class="text-[11px] text-slate-500 block">רמת בילירובין אחרונה ומצב מעקב צהבת</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-pumpingStatsCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🤱 סיכום מדדי שאיבות חלב אם</span>
                                <span class="text-[11px] text-slate-500 block">סך נפח שאיבה, כמות שאיבות וממוצע לסשן</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-coOpCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">🏆 סיכום קואופרטיב ההורים</span>
                                <span class="text-[11px] text-slate-500 block">חלוקת דיווחים וגיימיפיקציה של תמר וברק</span>
                            </div>
                        </label>
                    </div>
                </div>

                <!-- Category 3: Graphs & Charts -->
                <div>
                    <h3 class="text-sm font-black text-violet-600 mb-2.5 flex items-center gap-1">📈 גרפים ואנליטיקות</h3>
                    <div class="space-y-2">
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-feedingChartCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📊 גרף התפלגות תזונה יומית (מ"ל)</span>
                                <span class="text-[11px] text-slate-500 block">עמודות של חלב אם, תמ"ל וקולוסטרום לאורך זמן</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-diapersChartCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📊 גרף מעקב יציאות וחיתולים</span>
                                <span class="text-[11px] text-slate-500 block">גרף קווי של כמויות פיפי וקקי יומיות</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-weightChartCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📊 גרף מעקב עלייה במשקל</span>
                                <span class="text-[11px] text-slate-500 block">גרף מעקב של משקל התינוק בפועל וההערכה</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-hourlyChartCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📊 גרף פרופיל האכלה יומי</span>
                                <span class="text-[11px] text-slate-500 block">ממוצע נפחי האכלה לפי שעות היממה</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-bilirubinChartCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📊 גרף רמות בילירובין</span>
                                <span class="text-[11px] text-slate-500 block">מעקב אחר ירידת רמת הצהבת של התינוק</span>
                            </div>
                        </label>
                        <label class="flex items-center gap-3 p-2.5 bg-slate-50 border border-slate-200 rounded-xl cursor-pointer hover:bg-slate-100 transition shadow-sm">
                            <input type="checkbox" id="pref-pumpingChartCard" class="w-5 h-5 rounded text-blue-500 focus:ring-blue-500">
                            <div>
                                <span class="text-sm font-black text-slate-800 block">📊 גרף שאיבות חלב אם + 10 שאיבות אחרונות</span>
                                <span class="text-[11px] text-slate-500 block">גרף שאיבות יומי ורשימת שאיבות אחרונות מתחתיו</span>
                            </div>
                        </label>
                    </div>
                </div>

                <!-- Submit Button -->
                <button type="submit" class="w-full bg-gradient-to-r from-blue-500 to-indigo-600 hover:from-blue-600 hover:to-indigo-700 text-white font-black py-2.5 px-4 rounded-lg shadow-lg hover:shadow-xl transition transform active:scale-[0.98] text-lg flex justify-center items-center gap-2 mt-6">
                    <span>💾</span> שמירת שינויים ועדכון
                </button>
            </form>
        </div>
    </main>

    <!-- Footer -->
    <footer class="text-center py-6 text-xs text-slate-400">
        בייבי סנואו ❄️ הגדרות תצוגה מותאמות אישית
    </footer>

    <!-- Preferences Script -->
    <script>
        const cardIds = [
            'bottleTimerSection',
            'lastHourCard',
            'recentEventsCard',
            'vitaminDSection',
            'sterilizationSection',
            'feedingSummaryCard',
            'diaperSummaryCard',
            'weightSummaryCard',
            'jaundiceSummaryCard',
            'pumpingStatsCard',
            'coOpCard',
            'feedingChartCard',
            'diapersChartCard',
            'weightChartCard',
            'hourlyChartCard',
            'bilirubinChartCard',
            'pumpingChartCard'
        ];

        function loadDisplayPreferences() {{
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
                    const checkbox = document.getElementById('pref-' + id);
                    if (checkbox) {{
                        checkbox.checked = true;
                    }}
                }});
            }}
        }}

        function saveDisplayPreferences(event) {{
            event.preventDefault();
            const hidden = [];
            cardIds.forEach(id => {{
                if (document.getElementById('pref-' + id).checked) {{
                    hidden.push(id);
                }}
            }});
            
            const hiddenString = hidden.join(',');
            document.cookie = "hidden_cards=" + encodeURIComponent(hiddenString) + ";max-age=31536000;path=/";
            
            // Redirect to home
            window.location.href = "/";
        }}

        // Load on load
        loadDisplayPreferences();
    </script>
</body>
</html>
"""

class ThreadingHTTPServer(socketserver.ThreadingMixIn, http.server.HTTPServer):
    def __init__(self, server_address, RequestHandlerClass, app_state):
        self.app_state = app_state
        super().__init__(server_address, RequestHandlerClass)

def run_server(port=None, data_dir=None):
    if port is None:
        env_port = os.environ.get("PORT")
        port = int(env_port) if env_port else 8000
    if data_dir is None:
        data_dir = os.environ.get("DATA_DIR")
    
    # Initialize the AppState object on startup!
    app_state = AppState(port=port, data_dir=data_dir)
    
    # Make sure standard socket server allows address reuse to avoid port binding errors on restarts
    ThreadingHTTPServer.allow_reuse_address = True
    with ThreadingHTTPServer(("", app_state.port), BabyStatusHandler, app_state) as httpd:
        print(f"HTTP Server running at http://localhost:{app_state.port}")
        print("Ready for parents to view dashboard at '/' and add measurements at '/add'")
        try:
            httpd.serve_forever()
        except KeyboardInterrupt:
            print("\nShutting down server...")

if __name__ == "__main__":
    import argparse
    
    # Check for PORT environment variable as a fallback before command-line argument
    env_port = os.environ.get("PORT")
    default_port = int(env_port) if env_port else 8000
    env_data_dir = os.environ.get("DATA_DIR")
    
    parser = argparse.ArgumentParser(description="Run the Baby Snow Tracker HTTP server.")
    parser.add_argument(
        "-p", "--port",
        type=int,
        default=default_port,
        help=f"Port to run the server on (default: {default_port})"
    )
    parser.add_argument(
        "-d", "--data-dir",
        type=str,
        default=env_data_dir,
        help="Alternative path to the data directory (default: read from DATA_DIR env or 'data')"
    )
    args = parser.parse_args()
    
    run_server(args.port, args.data_dir)
