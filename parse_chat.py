from datetime import datetime, timedelta
import json
import os
import re

class ParseChatConfig:
    def __init__(self, base_dir=None, data_dir=None):
        self.base_dir = base_dir or os.path.dirname(os.path.abspath(__file__))
        self.data_dir = data_dir or os.path.join(self.base_dir, "data")
        os.makedirs(self.data_dir, exist_ok=True)
        self.chat_file_path = os.path.join(self.base_dir, "WhatsApp Chat with האכלות ויציאות ❄️🐣😊🍑.txt")
        self.output_feedings_path = os.path.join(self.data_dir, "feedings.json")
        self.output_diapers_path = os.path.join(self.data_dir, "diapers.json")
        self.output_measurements_path = os.path.join(self.data_dir, "measurements.json")
        self.output_all_events_path = os.path.join(self.data_dir, "all_events.json")

HEBREW_NUMBERS = {
    'חמש': 5, 'חמישה': 5, 'עשר': 10, 'עשרה': 10, 'חצי': 30, 'רבע': 15,
    'עשרים': 20, 'שלושים': 30, 'שלשים': 30, 'ארבעים': 40, 'חמישים': 50, 'שישים': 60
}

def parse_hebrew_number(text):
    for word, val in HEBREW_NUMBERS.items():
        if word == text.strip():
            return val
    return None

def extract_time_override(text, base_dt):
    # Check "לפני X דקות / חצי שעה"
    m = re.search(r'לפני\s+(איזה\s+)?חצי\s+שעה', text)
    if m:
        return base_dt - timedelta(minutes=30)
    m = re.search(r'לפני\s+(איזה\s+)?(\d+)\s+דק', text)
    if m:
        return base_dt - timedelta(minutes=int(m.group(2)))
    m = re.search(r'לפני\s+שעה', text)
    if m:
        return base_dt - timedelta(hours=1)
    
    # Specific times
    m = re.search(r'\bב[- ]?2\s+וחצי\b', text)
    if m:
        return base_dt.replace(hour=2, minute=30)
    
    m = re.search(r'\bב[- ]?6\s+בבוקר\b', text)
    if m:
        return base_dt.replace(hour=6, minute=0)
    
    if 'שבע ורבע' in text:
        return base_dt.replace(hour=7, minute=15)
        
    if '11 וארבעים' in text:
        return base_dt.replace(hour=11, minute=40)
        
    m = re.search(r'בשעה\s+(\d{1,2}):(\d{2})', text)
    if m:
        return base_dt.replace(hour=int(m.group(1)), minute=int(m.group(2)))
        
    if 'בחמש' in text:
        if base_dt.hour < 12:
            return base_dt.replace(hour=5, minute=0)
        else:
            return base_dt.replace(hour=17, minute=0)
            
    if 'רבע ל2' in text or 'ברבע ל-2' in text:
        return base_dt.replace(hour=1, minute=45)
        
    if 'בעשרה לחמש' in text:
        return base_dt.replace(hour=4, minute=50)
        
    if 'בעשר וחצי' in text:
        if base_dt.hour < 12:
            return base_dt.replace(hour=10, minute=30)
        else:
            return base_dt.replace(hour=22, minute=30)
            
    if 'חמישה ל7' in text or 'חמישה ל-7' in text:
        if base_dt.hour >= 12:
            return base_dt.replace(hour=18, minute=55)
        else:
            return base_dt.replace(hour=6, minute=55)
            
    return base_dt

def clean_text(text):
    return text.replace('*', '').strip()

def parse_chat_file(config=None):
    if config is None:
        config = ParseChatConfig()
    if not os.path.exists(config.chat_file_path):
        print(f"File not found: {config.chat_file_path}")
        return []

    with open(config.chat_file_path, 'r', encoding='utf-8') as f:
        lines = f.readlines()

    messages = []
    current_msg = None

    header_pattern = re.compile(r'^(\d{2}/\d{2}/\d{4}),\s*(\d{1,2}:\d{2})\s*-\s*([^:]+):\s*(.*)$')
    system_pattern = re.compile(r'^(\d{2}/\d{2}/\d{4}),\s*(\d{1,2}:\d{2})\s*-\s*(.*)$')

    for line_num, line in enumerate(lines, 1):
        line = line.strip()
        if not line:
            continue
            
        m_header = header_pattern.match(line)
        if m_header:
            if current_msg:
                messages.append(current_msg)
            date_str, time_str, sender, text = m_header.groups()
            current_msg = {
                'line_start': line_num,
                'date_str': date_str,
                'time_str': time_str,
                'sender': sender.strip(),
                'text': text,
                'lines': [text]
            }
        else:
            m_sys = system_pattern.match(line)
            if m_sys:
                if current_msg:
                    messages.append(current_msg)
                date_str, time_str, text = m_sys.groups()
                current_msg = {
                    'line_start': line_num,
                    'date_str': date_str,
                    'time_str': time_str,
                    'sender': 'System',
                    'text': text,
                    'lines': [text]
                }
            else:
                if current_msg:
                    current_msg['lines'].append(line)
                    current_msg['text'] += "\n" + line

    if current_msg:
        messages.append(current_msg)

    # Convert date and time to datetime
    for msg in messages:
        try:
            msg['datetime'] = datetime.strptime(f"{msg['date_str']} {msg['time_str']}", "%d/%m/%Y %H:%M")
        except ValueError:
            msg['datetime'] = None

    return messages

def extract_feeding_details(line_cleaned):
    # Helper to parse feeding amount and type with advanced regex heuristics
    feed_type = "unspecified_bottle"
    if any(k in line_cleaned for k in ['תמל', 'מפורק']):
        feed_type = "formula"
    elif any(k in line_cleaned for k in ['שאוב', 'חלב אם', 'שאבתי', 'שאיבה', 'אמא שלי']):
        feed_type = "breast_milk"
    elif any(k in line_cleaned for k in ['קולוסטרום', 'קולונסטרום', 'כולוסטרום', 'כולו', 'קולו']):
        feed_type = "colostrum"
    elif any(k in line_cleaned for k in ['הנקה', 'ינק', 'ציצי', 'שד', 'הציצי', 'יניקות']):
        feed_type = "breastfeeding"

    # Clean line for number extraction
    stripped = re.sub(r'\d{2}/\d{2}/\d{4}', '', line_cleaned)
    stripped = re.sub(r'\d{1,2}:\d{2}', '', stripped)
    stripped = re.sub(r'בשעה\s+\d{1,2}\s+ורבע', '', stripped)
    stripped = re.sub(r'ב[- ]?\d\s+וחצי', '', stripped)
    stripped = re.sub(r'ב\d\s+בבוקר', '', stripped)
    stripped = re.sub(r'משקל\s*[-:]?\s*\d+(\.\d+)?', '', stripped)
    stripped = re.sub(r'(בילירובין|בילי)\s*[-:]?\s*\d+(\.\d+)?', '', stripped)

    # 1. Look for explicit patterns like: "25 תמל" or "30 שאוב" or "10 סיסי"
    # match number followed by units/types
    m_unit = re.search(r'(\d+)\s*(סיסי|סס|מל|cc|תמל|מפורק|שאוב|חלב|קולוסטרום|קולונסטרום|כולוסטרום|קולו|כולו)', stripped)
    if m_unit:
        return int(m_unit.group(1)), feed_type

    # 2. Look for verb followed by number: "אכל 30" or "שתה 20" or "עוד 10" or "ועוד 10"
    m_verb = re.search(r'\b(אכל|שתה|אכלה|שתתה|עוד|\+)\s+(\d+)\b', stripped)
    if m_verb:
        return int(m_verb.group(2)), feed_type

    # 3. Look for "ב6 בבוקר 55" or "ב 2 וחצי 50" where amount is the last number
    m_time_amt = re.search(r'^(ב|בשעה)\s*(\d{1,2}|[א-ת]+)\s*(ו[א-ת]+)?\s*(בבוקר|בלילה)?\s*(\d+)\s*$', stripped.strip())
    if m_time_amt:
        return int(m_time_amt.group(5)), feed_type

    # 4. Sum multiple numbers if there is a plus sign, e.g. "30שאוב + 30 מפורק"
    if '+' in stripped:
        numbers = re.findall(r'\d+', stripped)
        if len(numbers) >= 2:
            vals = [int(n) for n in numbers if 1 <= int(n) <= 120]
            if len(vals) >= 2:
                # If both are present
                if 'שאוב' in line_cleaned and 'מפורק' in line_cleaned:
                    feed_type = "mixed"
                return sum(vals), feed_type

    # 5. Look for any single valid number
    numbers = [int(n) for n in re.findall(r'\d+', stripped)]
    valid_nums = [n for n in numbers if 1 <= n <= 120]
    if len(valid_nums) == 1:
        return valid_nums[0], feed_type
    elif len(valid_nums) > 1:
        # If there are multiple, e.g. "אכל ב7 וחצי בערך - 10"
        # Since "7" is the hour (and was not stripped), we want "10".
        # Let's return the one that is NOT part of a time or is the last one
        return valid_nums[-1], feed_type

    # 6. Hebrew numbers
    hebrew_val = parse_hebrew_number(line_cleaned)
    if hebrew_val:
        return hebrew_val, feed_type

    return None, feed_type

def extract_events(messages):
    feedings = []
    diapers = []
    measurements = []
    all_events = []

    messages_with_dt = [m for m in messages if m['datetime'] is not None]
    messages_with_dt.sort(key=lambda x: x['datetime'])

    for msg in messages_with_dt:
        sender = msg['sender']
        raw_text = msg['text']
        base_dt = msg['datetime']
        
        sub_lines = raw_text.split('\n')
        
        for idx, line in enumerate(sub_lines):
            line_cleaned = clean_text(line)
            if not line_cleaned:
                continue
                
            if '<Media omitted>' in line_cleaned or 'omitted' in line_cleaned.lower():
                continue
            if 'end-to-end encrypted' in line_cleaned:
                continue
            if 'changed' in line_cleaned or 'created group' in line_cleaned or 'added you' in line_cleaned:
                continue
            if 'deleted' in line_cleaned or 'You deleted this message' in line_cleaned:
                continue
            
            # Refined list of instruction keywords (ignoring these lines entirely)
            instruction_keywords = [
                'מרתיחים מים', 'בקבוק בפנים', 'חמים למגע', 'ערבוב קל מוזגים', 'פטמה מעל הלשון',
                'דרך הצד לראות', 'לסובב 90 מעלות', 'עוזר לגזים', 'גרפסים לשים', 'השגחה צמודה',
                'לא להזיז את העיניים', 'לא חיתול אלא לתת לישון', 'איך ידעת להפסיק', 'סנטר על השד',
                'אנחנו רוצים שביומיים', 'יועצת הנקה', 'מורן מלצר', 'מלביש אותו', 'החלפת לו לאחרונה',
                'ליז רופאה', 'בדיקה ב9 קומה 2', 'פתיחת תיק', 'את יודעת כמה', 'הבקבוק בכביסה',
                'שווה לקנות מחר', 'נכנס קקי גם לפופיק', 'נותנים מחכים', 'כל 5 סיסי גרפס', 'כל פעם'
            ]
            if any(k in line_cleaned for k in instruction_keywords):
                continue
                
            line_dt = extract_time_override(line_cleaned, base_dt)
            
            # --- WEIGHT EXTRACTION ---
            weight_match = re.search(r'משקל\s*[-:]?\s*(\d+(\.\d+)?)', line_cleaned)
            if weight_match:
                w_str = weight_match.group(1)
                try:
                    w_val = float(w_str)
                    if w_val < 10:  # e.g., 2.93 kg -> 2930 g
                        w_val = int(w_val * 1000)
                    else:
                        w_val = int(w_val)
                    
                    event = {
                        'type': 'weight',
                        'timestamp': line_dt.isoformat(),
                        'date': line_dt.strftime('%Y-%m-%d'),
                        'time': line_dt.strftime('%H:%M'),
                        'value': w_val,
                        'unit': 'g',
                        'sender': sender,
                        'text': line_cleaned
                    }
                    measurements.append(event)
                    all_events.append(event)
                    continue
                except ValueError:
                    pass

            # --- BILIRUBIN EXTRACTION ---
            bili_match = re.search(r'(בילירובין|בילי)\s*[-:]?\s*(\d+(\.\d+)?)', line_cleaned)
            if bili_match:
                b_str = bili_match.group(2)
                try:
                    b_val = float(b_str)
                    event = {
                        'type': 'bilirubin',
                        'timestamp': line_dt.isoformat(),
                        'date': line_dt.strftime('%Y-%m-%d'),
                        'time': line_dt.strftime('%H:%M'),
                        'value': b_val,
                        'sender': sender,
                        'text': line_cleaned
                    }
                    measurements.append(event)
                    all_events.append(event)
                    continue
                except ValueError:
                    pass

            # --- DIAPER EXTRACTION ---
            has_pee = 'פיפי' in line_cleaned or 'שדלף' in line_cleaned
            has_poop = 'קקי' in line_cleaned or 'יציאה' in line_cleaned
            
            if has_pee or has_poop:
                event = {
                    'type': 'diaper',
                    'timestamp': line_dt.isoformat(),
                    'date': line_dt.strftime('%Y-%m-%d'),
                    'time': line_dt.strftime('%H:%M'),
                    'pee': has_pee,
                    'poop': has_poop,
                    'details': line_cleaned,
                    'sender': sender,
                    'text': line_cleaned
                }
                diapers.append(event)
                all_events.append(event)
                
                # Check if this line ALSO contains feeding-related words or emojis
                feeding_words = ['אכל', 'שתה', 'ינק', 'שאוב', 'תמל', 'מפורק', 'חלב', 'הנקה', '🍼', '🥛', 'סיסי']
                if not any(w in line_cleaned for w in feeding_words):
                    continue

            # --- FEEDING EXTRACTION ---
            feeding_keywords = [
                'אכל', 'אכלה', 'אכילה', 'שתה', 'ינק', 'ינקה', 'יניקות', 'הנקה', 'ציצי', 'שד', 'הציצי', 
                'האכלה', 'האכיל', 'בקבוק', 'סיים את הבקבוק', 'בקבוק חדש', 'תמל', 'מפורק', 'שאוב', 
                'חלב אם', 'קולוסטרום', 'קולונסטרום', 'כולוסטרום', 'כולו', 'קולו', 'סיסי'
            ]
            has_feeding_kw = any(k in line_cleaned for k in feeding_keywords)
            has_bottle_emoji = '🍼' in line_cleaned or '🥛' in line_cleaned
            
            is_short_pure_num = False
            short_line = line_cleaned.strip()
            if len(short_line) < 15:
                if re.match(r'^[+-]?\s*\d+(\s*[+-]\s*\d+)*$', short_line):
                    is_short_pure_num = True
                elif re.match(r'^(עוד|~|בערך)?\s*\d+\s*(בערך|נגיד)?$', short_line):
                    is_short_pure_num = True
                elif short_line.strip() in HEBREW_NUMBERS:
                    is_short_pure_num = True
                    
            is_time_amount_pattern = False
            if re.match(r'^(ב|בשעה)\s*(\d{1,2}|[א-ת]+)\s*(ו[א-ת]+)?\s*(בבוקר|בלילה)?\s*\d+$', line_cleaned):
                is_time_amount_pattern = True

            if has_feeding_kw or has_bottle_emoji or is_short_pure_num or is_time_amount_pattern:
                feed_amount, feed_type = extract_feeding_details(line_cleaned)

                # Check breastfeeding duration
                duration_min = None
                duration_match = re.search(r'(\d+)\s*דק', line_cleaned)
                if duration_match and feed_type == "breastfeeding":
                    duration_min = int(duration_match.group(1))
                elif 'רבע שעה' in line_cleaned and feed_type == "breastfeeding":
                    duration_min = 15
                elif 'שעה' in line_cleaned and feed_type == "breastfeeding":
                    duration_min = 60

                # Validate feeding entry
                if feed_type == "breastfeeding" or feed_amount is not None:
                    event = {
                        'type': 'feeding',
                        'timestamp': line_dt.isoformat(),
                        'date': line_dt.strftime('%Y-%m-%d'),
                        'time': line_dt.strftime('%H:%M'),
                        'feed_type': feed_type,
                        'amount_ml': feed_amount,
                        'duration_min': duration_min,
                        'sender': sender,
                        'text': line_cleaned
                    }
                    feedings.append(event)
                    all_events.append(event)

    return feedings, diapers, measurements, all_events

if __name__ == "__main__":
    import argparse
    env_data_dir = os.environ.get("DATA_DIR")
    parser = argparse.ArgumentParser(description="Parse historical WhatsApp logs for Baby Snow Tracker.")
    parser.add_argument(
        "-d", "--data-dir",
        type=str,
        default=env_data_dir,
        help="Alternative path to the data directory (default: read from DATA_DIR env or 'data')"
    )
    args = parser.parse_args()

    config = ParseChatConfig(data_dir=args.data_dir)
    messages = parse_chat_file(config)
    print(f"Parsed {len(messages)} raw messages.")
    
    feedings, diapers, measurements, all_events = extract_events(messages)
    
    print(f"Extracted events:")
    print(f"- Feedings: {len(feedings)}")
    print(f"- Diapers: {len(diapers)}")
    print(f"- Measurements: {len(measurements)}")
    print(f"- Total unique events: {len(all_events)}")
    
    # Save to JSONs
    with open(config.output_feedings_path, 'w', encoding='utf-8') as f:
        json.dump(feedings, f, ensure_ascii=False, indent=2)
        
    with open(config.output_diapers_path, 'w', encoding='utf-8') as f:
        json.dump(diapers, f, ensure_ascii=False, indent=2)
        
    with open(config.output_measurements_path, 'w', encoding='utf-8') as f:
        json.dump(measurements, f, ensure_ascii=False, indent=2)
        
    with open(config.output_all_events_path, 'w', encoding='utf-8') as f:
        json.dump(all_events, f, ensure_ascii=False, indent=2)
        
    print("Successfully exported JSONs.")
