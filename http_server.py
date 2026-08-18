import http.server
import socketserver
import urllib.parse
import json
import os
import threading
from datetime import datetime
import generate_dashboard
from templating import render_template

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
            return generate_dashboard.load_json(path, [])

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
        elif path.startswith("/static/"):
            self.serve_static_file(path)
        else:
            self.send_response(404)
            self.end_headers()
            self.wfile.write(b"404 Not Found")

    def serve_static_file(self, path):
        rel_path = path[len("/static/"):]
        file_path = os.path.join(self.server.app_state.base_dir, "static", rel_path)
        if os.path.isfile(file_path):
            if file_path.endswith(".js"):
                content_type = "text/javascript; charset=utf-8"
            elif file_path.endswith(".css"):
                content_type = "text/css; charset=utf-8"
            else:
                content_type = "application/octet-stream"
            self.send_response(200)
            self.send_header("Content-Type", content_type)
            self.end_headers()
            with open(file_path, 'rb') as f:
                self.wfile.write(f.read())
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
                    data = generate_dashboard.load_json(file_path, [])
                    if not isinstance(data, list):
                        continue
                    original_len = len(data)
                    for i in range(len(data)):
                        ev = data[i]
                        if (ev.get('timestamp') == timestamp and 
                            ev.get('sender') == sender and 
                            ev.get('text') == text):
                            data.pop(i)
                            break
                    if len(data) < original_len:
                        try:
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
        return render_template(
            "add_page.html",
            current_date=now.strftime('%Y-%m-%d'),
            current_time=now.strftime('%H:%M'),
        )


    def get_settings_page_html(self):
        return render_template("settings_page.html")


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
