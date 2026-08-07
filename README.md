# ❄️ Baby Snow Tracker (בייבי סנואו) 🐣

An interactive, responsive mobile-first baby metrics dashboard and logger built for tracking newborn statistics (feedings, diaper changes, weight growth, and jaundice/bilirubin levels). The application combines automated natural language parsing of exported WhatsApp logs with a real-time parenting co-op logging interface.

---

## 📱 Mobile Visual Preview

The tracking dashboard is completely optimized for a mobile-first experience so parents can easily view data and log new events on-the-go.

| 🏠 Main Dashboard | 🍼 Add Log: Feeding | 🍑 Add Log: Diapers |
| :---: | :---: | :---: |
| <img src="screenshots/dashboard_mobile_top.png" width="250" alt="Main Dashboard" /> | <img src="screenshots/add_measurement_mobile.png" width="250" alt="Add Feeding Log" /> | <img src="screenshots/add_diaper_mobile.png" width="250" alt="Add Diaper Log" /> |

<p align="left">
  <b>📊 Daily Feeding Analysis Chart (🥛 Breast Milk, 🍼 Formula, 🌟 Colostrum)</b><br>
  <img src="screenshots/feeding_chart_mobile.png" width="250" alt="Daily Feeding Chart" />
</p>

---

## ✨ Core Features

### 1. 🤖 WhatsApp Chat Parser & Syncer (`parse_chat.py`)
* **Heuristic NLP Parsing**: Automatically processes raw WhatsApp chat export logs (`WhatsApp Chat with האכלות ויציאות ❄️🐣😊🍑.txt`).
* **Natural Language Understanding**: Parses colloquial Hebrew text (e.g., `"לפני חצי שעה"`, `"אכל 30"`, `"פיפי וקקי"`, `"משקל 2.930"`) to accurately extract timestamps, event types, parents, amounts, and descriptions.
* **Historical Extraction**: Instantly reconstructs thousands of data points from day one.

### 2. ⏱️ Real-Time Active Bottle Countdown Timer
* **Safe Feeding Safeguard**: Track bottle expiration times automatically. When a baby starts drinking from a prepared bottle, a **1-hour safe countdown timer** triggers.
* **Visual Warnings**: Changes from blue (safe) to a flashing red warning alert (expired) when 1 hour passes, alerting parents to discard remaining milk and prevent bacteria buildup.

### 3. 📈 Nutrition-Driven Dynamic Growth Model
* **Predictive Baby Growth Algorithm**: When physical weight scales are missing for certain days, the script computes a custom growth model.
* **Intelligent Extrapolation**: Calculates standard newborn maintenance needs based on baby weight (~150ml of milk per kg), then translates any excess consumed volume (breast milk or formula, with direct breastfeeding estimated as 50ml sessions) into a weight gain estimation.
* **Physiological Bounds**: Ensures predicted daily gains remain realistic (bounded between 15g and 40g per day).

### 4. 📊 High-Definition Interactive Charts (Chart.js)
* **Nutritional Breakdown Chart**: Stacked bar chart tracing daily intakes of Breast Milk (🥛), Formula (🍼), Colostrum (🌟), and Mixed volumes.
* **Diaper Frequency Tracker**: Visualizes daily pee (💦) and poop (💩) counts to monitor newborn health.
* **Weight Trend Plot**: Traces actual weight scale measurements vs. the custom dynamic model.
* **Hourly Feeding Profile**: Maps 24-hour feeding volumes so parents can see exactly what hours of the day the baby tends to eat the most.
* **Bilirubin Drop Rate**: Tracks neonatal jaundice clearance levels.

### 5. 🏆 Parenting Co-Op Game (Barak vs. Tamar)
* **Balanced Parental Support**: Gamifies reporting splits between parents **Barak** and **Tamar (Wonder Woman)** to encourage collaborative logging.
* **Contribution Breakdown**: Displays percentage graphs and charts tracking who reported how many feedings, diaper changes, and measurements.

### 6. ✍️ Seamless Manual Logging Interface (`/add`)
* **Quick-Tap Inputs**: Rapid logging of feedings, diapers, daily Vitamin D drops, daily sterilization, scale weight, and bilirubin.
* **Smart Cookie Persistence**: Remembers the last reporting parent and feeding preference to eliminate redundant clicks.

---

## 🛠️ Architecture & Tech Stack

```
           [ WhatsApp Export TXT ]
                      │
              (parse_chat.py)
                      │
       [ feedings / diapers / measurements .json ] ◄───┐ (Appends new entries)
                      │                                │
            (generate_dashboard.py)                     │
                      │                                │
         [ baby_status_analysis.html ]                 │
                      │                                │
              (http_server.py) ────────────────────────┘
                      │
               [ Port 8000 Web UI ]
```

* **Backend**: Pure Python 3 (`http.server`, `socketserver`, `json`, `re`).
* **Frontend**: Responsive Tailwind CSS, interactive Chart.js, HTML5.
* **Persistence**: Flat-file JSON databases (`feedings.json`, `diapers.json`, etc.) coupled with thread-safe file locks (`threading.Lock`).

---

## 🚀 Setup & Execution

### 1. Run the Python Server
Ensure Python 3 is installed. In the root directory, start the server on the default port (8000):
```bash
python3 http_server.py
```

To run the server on a different port (e.g., for testing), use the `-p` or `--port` option, or set the `PORT` environment variable:
```bash
python3 http_server.py --port 8080
# OR
PORT=8080 python3 http_server.py
```

* **Dashboard URL**: [http://localhost:8000/](http://localhost:8000/) (or your configured port)
* **Manual Logger URL**: [http://localhost:8000/add](http://localhost:8000/add) (or your configured port)

The server will automatically regenerate the `baby_status_analysis.html` report on every reload, ensuring real-time manual logs are instantly visible on the charts.

### 2. Parse Historical WhatsApp Logs
If you have a new exported chat log file, place it in the root folder as `WhatsApp Chat with האכלות ויציאות ❄️🐣😊🍑.txt` and run:
```bash
python3 parse_chat.py
```
This updates the JSON databases, which will then be picked up by the dashboard server automatically.

---

## ❤️ Made with Love
Created for Baby Snow by parents Barak & Tamar ❄️🐣
