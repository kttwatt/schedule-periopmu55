#!/usr/bin/env python3
"""Generate index.html (ตารางเรียน) from schedule.md (authoritative) + schedule.json (course meta).

schedule.md is the hand-reconciled source of truth: it already reflects cancellations
("เลื่อน", marked with ❌) and sessions moved to later dates. schedule.json is only used
for course header metadata (code/name/program/period).
"""
import json
import os
import re
import html
from datetime import datetime, timedelta
from urllib.parse import quote

# Course-materials doc-chip feature (📄 filename links under each session).
# Parked for now, but parsing/mapping logic stays intact — flip to True to
# bring back doc-chip rendering + its CSS without touching anything else.
DOC_CHIPS = False

# Public link for the Friendship memory book. The URL comes from a tunnel that can
# rotate, so it lives in friends_url.txt (updated by scripts/update_friends_url.sh)
# and is baked into index.html at build time.
_FRIENDS_URL_FILE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "friends_url.txt")
FRIENDS_URL_DEFAULT = "https://d97a6d6ea2f90a.app.lhr.life/"


def friends_url():
    try:
        with open(_FRIENDS_URL_FILE, encoding="utf-8") as f:
            url = f.read().strip()
    except OSError:
        url = ""
    url = url or FRIENDS_URL_DEFAULT
    try:                                   # cache-buster: bump whenever the book is rebuilt
        import hashlib
        with open(os.path.expanduser("~/friendship/site/index.html"), "rb") as f:
            v = hashlib.md5(f.read()).hexdigest()[:8]
        url += ("&" if "?" in url else "?") + "v=" + v
    except OSError:
        pass
    return url

THAI_MONTHS = [
    "", "ม.ค.", "ก.พ.", "มี.ค.", "เม.ย.", "พ.ค.", "มิ.ย.",
    "ก.ค.", "ส.ค.", "ก.ย.", "ต.ค.", "พ.ย.", "ธ.ค.",
]

FORMAT_META = {
    "onsite":    {"label": "Onsite", "class": "fmt-onsite"},
    "hybrid":    {"label": "Hybrid", "class": "fmt-hybrid"},
    "online":    {"label": "Online", "class": "fmt-online"},
    "selfstudy": {"label": "Self-study", "class": "fmt-selfstudy"},
    "exam":      {"label": "สอบ", "class": "fmt-exam"},
    "clinical":  {"label": "Clinical", "class": "fmt-clinical"},
    "sitevisit": {"label": "Site visit", "class": "fmt-sitevisit"},
}

LINK_RE = re.compile(r'\[([^\]]+)\]\(([^)]+)\)')
BOLD_RE = re.compile(r'\*\*([^*]+)\*\*')
URL_RE = re.compile(r'https?://\S+')
INLINE_RE = re.compile(f'(?:{LINK_RE.pattern})|(?:{BOLD_RE.pattern})|(?:{URL_RE.pattern})')

MATERIALS_REPO_RAW = "https://github.com/kttwatt/schedule-materials/raw/main"

# schedule.md's เอกสารเรียน column links point at old flat materials/ paths.
# The actual files now live in kttwatt/schedule-materials, reorganized into
# category subfolders. Map each old path -> new subfolder/filename.
MATERIALS_MAP = {
    "materials/2026-08-19-ethics-law-prangtip.pdf": "02-leadership/2026-08-19-ethics-law-prangtip.pdf",
    "materials/2026-08-20-leadership-autchariya.pdf": "02-leadership/2026-08-20-leadership-autchariya.pdf",
    "materials/2026-08-20-communication-autchariya.pdf": "02-leadership/2026-08-20-communication-autchariya.pdf",
    "materials/2026-08-21-psycho-social-assessment.pdf": "02-leadership/2026-08-21-psycho-social-assessment.pdf",
    "materials/Lecture_Workforce_August2026.pdf": "02-leadership/Lecture_Workforce_August2026.pdf",
    "materials/2026-08-21-health-economics-pichet.pdf": "01-orientation-policy/2026-08-21-health-economics-pichet.pdf",
    "materials/2026-08-21-health-financing-pichet.pdf": "01-orientation-policy/2026-08-21-health-financing-pichet.pdf",
    "materials/unit1-health-policy.pdf": "01-orientation-policy/unit1-health-policy.pdf",
    "materials/unit1-policy-slides.pdf": "01-orientation-policy/unit1-policy-slides.pdf",
    "materials/2026-08-24-unit3-perioperative-concepts.pdf": "03-perioperative/2026-08-24-unit3-perioperative-concepts.pdf",
    "materials/2026-08-26-ha-certification.pdf": "03-perioperative/2026-08-26-ha-certification.pdf",
    "materials/rubric-takehome-exam.docx": "05-assignments/rubric-takehome-exam.docx",
    "materials/Workshop_Workforce_August2026.docx": "05-assignments/Workshop_Workforce_August2026.docx",
    "materials/Workshop_Workforce_August2026.md": "05-assignments/Workshop_Workforce_August2026.md",
    "materials/กลุ่ม Policy+Workforce_เฉพาะทางสาขาการพยาบาลปริศัลยกรรม 55 ก1.md":
        "06-seminars/กลุ่ม Policy+Workforce_เฉพาะทางสาขาการพยาบาลปริศัลยกรรม 55 ก1.md",
}


def materials_link_href(old_path):
    """Map an old materials/... path (as written in schedule.md) to a raw
    GitHub URL in the private kttwatt/schedule-materials repo."""
    new_path = MATERIALS_MAP.get(old_path)
    if not new_path:
        return None
    return f"{MATERIALS_REPO_RAW}/{quote(new_path)}"


def render_materials(materials_text):
    """Render the เอกสารเรียน cell as small doc-link chips."""
    if not materials_text or materials_text == "-":
        return ""
    chips = []
    for label, path in LINK_RE.findall(materials_text):
        href = materials_link_href(path)
        if not href:
            continue
        chips.append(f'<a class="doc-chip" href="{esc(href)}" target="_blank" rel="noopener">📄 {esc(label)}</a>')
    if not chips:
        return ""
    return f'<span class="materials">{"".join(chips)}</span>'


def esc(s):
    return html.escape(s or "", quote=True)


def sdel(text):
    """Convert markdown ~~strikethrough~~ to <s> in already-escaped text."""
    return re.sub(r"~~([^~]*?)~~", r"<s>\1</s>", text)


DEPT_RE = re.compile(r"\b(ORTHO|OBGYN|NEURO|GEN|EYE|CVT|ENT|URO)\b")


def emphasize_dept(escaped_text):
    """Bold + colour the department tag (ORTHO/GEN/EYE/…) in an already-escaped topic."""
    return DEPT_RE.sub(lambda m: f'<b class="dept">{m.group(0)}</b>', escaped_text)


def render_inline(text):
    """Minimal markdown -> HTML: [text](url), **bold**, bare URLs."""
    if not text:
        return ""
    out = []
    pos = 0
    for m in INLINE_RE.finditer(text):
        out.append(esc(text[pos:m.start()]))
        if m.group(1) is not None:
            out.append(f'<a href="{esc(m.group(2))}">{esc(m.group(1))}</a>')
        elif m.group(3) is not None:
            out.append(f'<strong>{esc(m.group(3))}</strong>')
        else:
            url = m.group(0)
            out.append(f'<a href="{esc(url)}">{esc(url)}</a>')
        pos = m.end()
    out.append(esc(text[pos:]))
    return re.sub(r"~~([^~]*?)~~", r"<s>\1</s>", "".join(out))


def thai_date(iso_date):
    try:
        d = datetime.strptime(iso_date, "%Y-%m-%d")
    except (ValueError, TypeError):
        return iso_date or ""
    return f"{d.day} {THAI_MONTHS[d.month]} {d.year + 543}"


MONTH_TO_NUM = {m: i for i, m in enumerate(THAI_MONTHS) if m}
DATE_TEXT_RE = re.compile(r"(\d{1,2})\s+(\S+)\s+(\d{4})")


def parse_thai_date_text(date_text):
    """'จ. 17 ส.ค. 2569' -> '2026-08-17' (Buddhist year, Thai month abbrev)."""
    m = DATE_TEXT_RE.search(date_text or "")
    if not m:
        return None
    day, month_th, year_be = m.groups()
    month = MONTH_TO_NUM.get(month_th)
    if not month:
        return None
    try:
        d = datetime(int(year_be) - 543, month, int(day))
    except ValueError:
        return None
    return d.strftime("%Y-%m-%d")


def split_row(line):
    parts = line.strip().split("|")
    return [p.strip() for p in parts[1:-1]]


def is_separator_row(cells):
    return all(re.fullmatch(r"-+", c) for c in cells if c)


def parse_schedule_md(text):
    lines = text.splitlines()
    n = len(lines)
    i = 0

    # --- main schedule table ---
    while i < n and not lines[i].startswith("| วันที่"):
        i += 1
    i += 1  # header row
    i += 1  # separator row

    main_rows = []
    while i < n and not lines[i].startswith("## "):
        if lines[i].startswith("|"):
            main_rows.append(lines[i])
        i += 1

    sessions = []
    week_label = ""
    for line in main_rows:
        cells = split_row(line)
        if is_separator_row(cells):
            continue
        m = re.fullmatch(r"\*\*(.+)\*\*", cells[0])
        if m:
            week_label = m.group(1)
            continue
        if len(cells) < 6:
            continue
        date_text, time_text, unit, topic, lecturer, room = cells[:6]
        materials = cells[7] if len(cells) > 7 else ""
        if "ไม่มีข้อมูลในเอกสารต้นฉบับ" in topic:
            continue
        cancelled = topic.startswith("❌")
        topic = topic.lstrip("❌").strip()
        sessions.append({
            "week": week_label,
            "date_text": date_text,
            "time": time_text,
            "unit": unit,
            "topic": topic,
            "lecturer": lecturer,
            "room": room,
            "cancelled": cancelled,
            "materials": materials,
        })

    # --- homework table ---
    while i < n and "การบ้าน/งานส่ง" not in lines[i]:
        i += 1
    while i < n and not lines[i].startswith("| งาน"):
        i += 1
    i += 1  # header
    i += 1  # separator

    hw_rows = []
    while i < n and lines[i].startswith("|"):
        hw_rows.append(lines[i])
        i += 1

    homework = []
    for line in hw_rows:
        cells = split_row(line)
        if is_separator_row(cells) or len(cells) < 5:
            continue
        homework.append(cells)

    notes = []
    while i < n and not lines[i].startswith("## "):
        stripped = lines[i].strip()
        if stripped.startswith(">"):
            notes.append(stripped.lstrip(">").strip())
        i += 1

    return sessions, homework, notes


def detect_format(topic, room):
    t, r = topic, room
    rl = r.lower()
    tl = t.lower()
    if "สอบ" in t or "สอบ" in r:
        return "exam"
    if "hybrid" in rl:
        return "hybrid"
    if "online" in rl:
        return "online"
    if "self-study" in tl or "self-study" in rl:
        return "selfstudy"
    if "clinical practice" in rl or "clinical practice" in tl:
        return "clinical"
    if "site visit" in rl:
        return "sitevisit"
    return "onsite"


def pill_label(fmt, room):
    meta = FORMAT_META[fmt]
    if fmt in ("onsite", "clinical", "sitevisit") and room and room != "-":
        return room
    return meta["label"]


def group_by_day(sessions):
    days = []
    for s in sessions:
        if not days or days[-1]["date_text"] != s["date_text"]:
            days.append({
                "date_text": s["date_text"],
                "week": s["week"],
                "date_iso": parse_thai_date_text(s["date_text"]),
                "sessions": [],
            })
        days[-1]["sessions"].append(s)
    return days


THAI_WEEKDAYS = ["วันจันทร์", "วันอังคาร", "วันพุธ", "วันพฤหัสบดี", "วันศุกร์", "วันเสาร์", "วันอาทิตย์"]

# Official Thai public holidays that fall on non-class days in the term (17 ส.ค. – 4 ธ.ค. 69).
HOLIDAY_NAMES = {
    "2026-10-13": "วันนวมินทรมหาราช (คล้ายวันสวรรคต ร.9)",
    "2026-10-23": "วันปิยมหาราช",
}

def full_thai_date(iso):
    """'2026-08-29' -> 'วันเสาร์ 29 ส.ค. 2569'."""
    try:
        d = datetime.strptime(iso, "%Y-%m-%d")
    except (ValueError, TypeError):
        return iso or ""
    return f"{THAI_WEEKDAYS[d.weekday()]} {d.day} {THAI_MONTHS[d.month]} {d.year + 543}"


def with_weekends_holidays(days):
    """Fill in every calendar day between first and last session as a visible day block,
    marking days without sessions (weekends / holidays) as 'วันหยุด'."""
    real = [d for d in days if d.get("date_iso")]
    if len(real) < 2:
        return days
    by_iso = {}
    for d in real:
        # merge duplicate iso (shouldn't happen, but be safe): keep sessions combined
        if d["date_iso"] in by_iso:
            by_iso[d["date_iso"]]["sessions"].extend(d["sessions"])
        else:
            by_iso[d["date_iso"]] = d
    isos = sorted(by_iso.keys())
    start = datetime.strptime(isos[0], "%Y-%m-%d")
    end = datetime.strptime(isos[-1], "%Y-%m-%d")
    out = []
    cur = start
    while cur <= end:
        iso = cur.strftime("%Y-%m-%d")
        if iso in by_iso:
            out.append(by_iso[iso])
        else:
            out.append({
                "date_text": "",
                "week": "",
                "date_iso": iso,
                "sessions": [],
                "holiday": True,
            })
        cur += timedelta(days=1)
    return out


def render_session_row(s):
    fmt = detect_format(s["topic"], s["room"])
    classes = ["row"]
    if s["cancelled"]:
        classes.append("cancelled")

    time_html = f'<span class="time">{esc(s["time"])}</span>' if s["time"] and s["time"] != "-" else '<span class="time">–</span>'

    unit_html = ""
    if s["unit"] and s["unit"] != "-":
        unit_html = f'<span class="unit">{esc(s["unit"])}</span>'

    topic_html = f'<span class="topic">{unit_html}{emphasize_dept(sdel(esc(s["topic"])))}</span>'

    who_html = f'<span class="who">{esc(s["lecturer"])}</span>' if s["lecturer"] and s["lecturer"] != "-" else ""

    if s["cancelled"]:
        pill_html = '<span class="pill fmt-cancelled">เลื่อน</span>'
    else:
        meta = FORMAT_META[fmt]
        pill_html = f'<span class="pill {meta["class"]}">{esc(pill_label(fmt, s["room"]))}</span>'

    materials_html = render_materials(s.get("materials")) if DOC_CHIPS else ""
    if materials_html:
        classes.append("has-materials")

    body_html = f'<div class="row-body"><div class="topic-line">{topic_html}{pill_html}</div>{who_html}{materials_html}</div>'
    row_main_html = f'<div class="row-main">{time_html}{body_html}</div>'

    return f'<div class="{" ".join(classes)}">{row_main_html}</div>'


def render_day(day, prev_week):
    week_html = ""
    if day["week"] and day["week"] != prev_week:
        week_html = f'<div class="week-div">{esc(day["week"])}</div>'
    if day.get("sessions"):
        rows_html = "\n".join(render_session_row(s) for s in day["sessions"])
    else:
        note = HOLIDAY_NAMES.get(day.get("date_iso")) or "วันหยุด"
        rows_html = f'<div class="holiday-row">— {esc(note)} —</div>'
    date_attr = f' data-date="{esc(day["date_iso"])}"' if day.get("date_iso") else ""
    head_text = day.get("date_text") or full_thai_date(day.get("date_iso")) or ""
    cls = ' class="day holiday"' if day.get("holiday") else ' class="day"'
    week_link_html = ""
    if day.get("sessions") and day.get("date_iso"):
        week_link_html = (
            f'<button type="button" class="day-week-link" data-date="{esc(day["date_iso"])}">'
            f"ดูรายสัปดาห์</button>"
        )
    return week_html + f"""<section{cls}{date_attr}>
  <div class="day-head"><span class="day-head-text">{esc(expand_day_abbrev(head_text))}</span>{week_link_html}</div>
  {rows_html}
</section>"""


DAY_FULL = {
    "จ.": "วันจันทร์", "อ.": "วันอังคาร", "พ.": "วันพุธ",
    "พฤ.": "วันพฤหัสบดี", "ศ.": "วันศุกร์", "ส.": "วันเสาร์",
    "อา.": "วันอาทิตย์",
}
DAY_ABBR_RE = re.compile(r"^(จ\.|อ\.|พ\.|พฤ\.|ศ\.|ส\.|อา\.)\s+")

def expand_day_abbrev(date_text):
    """'จ. 17 ส.ค. 2569' -> 'วันจันทร์ 17 ส.ค. 2569'."""
    m = DAY_ABBR_RE.match(date_text or "")
    if not m:
        return date_text or ""
    return DAY_FULL[m.group(1)] + " " + date_text[len(m.group(0)):]


TIME_SPAN_RE = re.compile(r"(\d{1,2})[.:](\d{2})\s*[–-]\s*(\d{1,2})[.:](\d{2})")

GRID_START_MIN = 8 * 60
GRID_END_MIN = 17 * 60
SLOT_MIN = 30
SLOT_COUNT = (GRID_END_MIN - GRID_START_MIN) // SLOT_MIN  # 18 half-hour slots, 08:00-17:00

GRID_WEEKDAY_ABBR = ["จ.", "อ.", "พ.", "พฤ.", "ศ."]  # Mon..Fri
GRID_WEEKDAY_CLASS = ["wg-mon", "wg-tue", "wg-wed", "wg-thu", "wg-fri"]


def parse_time_span(time_text):
    """'09.00–10.00' -> (540, 600) minutes since midnight; None if unparsable."""
    m = TIME_SPAN_RE.search(time_text or "")
    if not m:
        return None
    h1, m1, h2, m2 = m.groups()
    start = int(h1) * 60 + int(m1)
    end = int(h2) * 60 + int(m2)
    if end <= start:
        return None
    return start, end


def minutes_to_slot(mins):
    slot = round((mins - GRID_START_MIN) / SLOT_MIN)
    return max(0, min(SLOT_COUNT, slot))


def build_week_grids(sessions):
    """Group sessions by real calendar week (Mon-Fri) into per-weekday buckets
    for the grid view. The source data's "สัปดาห์ที่ X" label is staggered
    (Friday of the prior calendar week + Mon-Thu of the next), which doesn't
    match a real Mon-Fri week, so we ignore it for grouping and instead key
    each session on its own calendar Monday."""
    by_monday = {}
    for s in sessions:
        iso = parse_thai_date_text(s.get("date_text"))
        if not iso:
            continue
        span = parse_time_span(s.get("time"))
        if not span:
            continue
        d = datetime.strptime(iso, "%Y-%m-%d")
        monday_iso = (d - timedelta(days=d.weekday())).strftime("%Y-%m-%d")
        by_monday.setdefault(monday_iso, []).append((iso, span[0], span[1], s))

    grids = []
    for n, monday_iso in enumerate(sorted(by_monday.keys()), start=1):
        entries = by_monday[monday_iso]
        anchor = datetime.strptime(monday_iso, "%Y-%m-%d")
        day_buckets = [[] for _ in range(5)]
        for iso, start, end, s in entries:
            d = datetime.strptime(iso, "%Y-%m-%d")
            idx = d.weekday()  # 0=Mon .. 4=Fri
            day_buckets[idx].append((start, end, s))
        days = []
        for idx in range(5):
            day_date = anchor + timedelta(days=idx)
            days.append({
                "idx": idx,
                "date_iso": day_date.strftime("%Y-%m-%d"),
                "day_num": day_date.day,
                "sessions": sorted(day_buckets[idx], key=lambda t: t[0]),
            })
        grids.append({"label": f"สัปดาห์ที่ {n}", "days": days})
    return grids


def assign_lanes(day_sessions):
    """Greedy interval packing: place (start,end,s) tuples into the fewest
    overlapping lanes. Returns (list of (lane, start_slot, end_slot, s), lane_count)."""
    lane_ends = []
    placed = []
    for start, end, s in day_sessions:
        start_slot = minutes_to_slot(start)
        end_slot = minutes_to_slot(end)
        if end_slot <= start_slot:
            continue
        lane_idx = None
        for li, lend in enumerate(lane_ends):
            if start_slot >= lend:
                lane_idx = li
                break
        if lane_idx is None:
            lane_idx = len(lane_ends)
            lane_ends.append(end_slot)
        else:
            lane_ends[lane_idx] = end_slot
        placed.append((lane_idx, start_slot, end_slot, s))
    return placed, max(len(lane_ends), 1)


def render_grid_session(start_slot, end_slot, row, s, weekday_class):
    classes = ["wg-session", weekday_class]
    if s["cancelled"]:
        classes.append("wg-cancelled")
    topic = s["topic"]
    lecturer = s["lecturer"] if s["lecturer"] and s["lecturer"] != "-" else ""
    room = s["room"] if s["room"] and s["room"] != "-" else ""
    unit = s["unit"] if s["unit"] and s["unit"] != "-" else ""
    time_text = s["time"] if s["time"] and s["time"] != "-" else ""
    fmt = detect_format(topic, s["room"])
    fmt_label = pill_label(fmt, s["room"])
    title = f"{topic} — {lecturer}" if lecturer else topic
    meta_html = ""
    if lecturer or room:
        room_html = f'<span class="wg-room">{esc(room)}</span>' if room else ""
        meta_html = f'<div class="wg-meta"><span class="wg-lect">{esc(lecturer)}</span>{room_html}</div>'
    style = f"grid-column:{start_slot + 2}/{end_slot + 2}; grid-row:{row}"
    data_attrs = (
        f'data-topic="{esc(topic)}" data-lecturer="{esc(lecturer)}" data-room="{esc(room)}" '
        f'data-time="{esc(time_text)}" data-unit="{esc(unit)}" data-fmt="{esc(fmt)}" '
        f'data-fmt-class="{esc(FORMAT_META[fmt]["class"])}" data-fmt-label="{esc(fmt_label)}" '
        f'data-cancelled="{"1" if s["cancelled"] else "0"}"'
    )
    return (f'<div class="{" ".join(classes)}" style="{style}" title="{esc(title)}" {data_attrs}>'
            f'<div class="wg-topic">{emphasize_dept(esc(topic))}</div>{meta_html}</div>')


def render_grid_free(start_slot, end_slot, row):
    if end_slot <= start_slot:
        return ""
    style = f"grid-column:{start_slot + 2}/{end_slot + 2}; grid-row:{row}"
    return f'<div class="wg-free" style="{style}"></div>'


def render_week_grid(week_label, days):
    row = 2  # row 1 = hour header
    body_parts = []
    for day in days:
        weekday_class = GRID_WEEKDAY_CLASS[day["idx"]]
        abbr = GRID_WEEKDAY_ABBR[day["idx"]]
        placed, lane_count = assign_lanes(day["sessions"])
        has_sessions = "1" if placed else "0"
        row_start = row
        for lane in range(lane_count):
            lane_items = sorted((p for p in placed if p[0] == lane), key=lambda p: p[1])
            cursor = 0
            for _, start_slot, end_slot, s in lane_items:
                if start_slot > cursor:
                    body_parts.append(render_grid_free(cursor, start_slot, row))
                body_parts.append(render_grid_session(start_slot, end_slot, row, s, weekday_class))
                cursor = max(cursor, end_slot)
            if cursor < SLOT_COUNT:
                body_parts.append(render_grid_free(cursor, SLOT_COUNT, row))
            row += 1
        body_parts.append(
            f'<div class="wg-daylabel {weekday_class}" data-date="{esc(day["date_iso"])}" '
            f'data-has-class="{has_sessions}" style="grid-column:1; grid-row:{row_start}/{row}">'
            f'{esc(abbr)} {day["day_num"]}</div>'
        )
    header_parts = ['<div class="wg-corner" style="grid-column:1; grid-row:1"></div>']
    for i in range(9):
        hour = 8 + i
        col = 2 + i * 2
        header_parts.append(
            f'<div class="wg-hour" style="grid-column:{col}/{col + 2}; grid-row:1">'
            f'<span>{hour:02d}:00</span></div>'
        )
    # คอลัมน์ปลายตาราง: แสดงป้าย 17:00 แยกออกมา ไม่ให้ทับกับ 16:00
    header_parts.append(
        '<div class="wg-hour-end" style="grid-column:20; grid-row:1">17:00</div>'
    )
    grid_html = "".join(header_parts) + "".join(body_parts)
    return f"""<section class="week-grid">
  <h3 class="week-grid-title">{esc(week_label)}</h3>
  <div class="grid-scroll">
    <div class="wgrid">{grid_html}</div>
  </div>
</section>"""


def build_grid_view(sessions):
    grids = build_week_grids(sessions)
    return "\n".join(render_week_grid(g["label"], g["days"]) for g in grids)


def render_homework(homework, notes):
    if not homework:
        return ""
    header = ["งาน", "วิชา/หน่วย", "กำหนดส่ง", "คะแนน", "ลิงก์"]
    thead = "".join(f"<th>{esc(h)}</th>" for h in header)
    rows = []
    for cells in homework:
        tds = "".join(f"<td>{render_inline(c)}</td>" for c in cells)
        rows.append(f"<tr>{tds}</tr>")
    notes_html = ""
    if notes:
        items = "".join(f"<li>{render_inline(n)}</li>" for n in notes)
        notes_html = f'<ul class="hw-notes">{items}</ul>'
    return f"""
<section class="homework">
  <h2>การบ้าน/งานส่ง</h2>
  <div class="hw-table-wrap">
    <table>
      <thead><tr>{thead}</tr></thead>
      <tbody>{"".join(rows)}</tbody>
    </table>
  </div>
  {notes_html}
</section>"""


CSS = """
:root {
  --bg: #f6f7f9;
  --card: #fff;
  --text: #1f2530;
  --muted: #6b7280;
  --border: #e5e9f0;
  --primary: #2563eb;
  --primary-light: #eaf1fe;
  --exam: #dc2626;
  --exam-light: #fdecec;
  --hybrid: #7c3aed;
  --hybrid-light: #f1ebfe;
  --online: #0e7490;
  --online-light: #cffafe;
  --selfstudy: #6b7280;
  --selfstudy-light: #eef0f3;
  --clinical: #059669;
  --clinical-light: #e6f7f1;
  --sitevisit: #d97706;
  --sitevisit-light: #fdf2e2;
  --today: #166534;
  --today-light: #dcfce7;
  --today-text: #14532d;
  --eval: #f97316;
  --grid-mon: #fff3b0;
  --grid-mon-text: #7a5b00;
  --grid-tue: #ffd6ea;
  --grid-tue-text: #97295a;
  --grid-wed: #d5f5d0;
  --grid-wed-text: #1f6b2e;
  --grid-thu: #ffe0c2;
  --grid-thu-text: #9a4b00;
  --grid-fri: #cfeeff;
  --grid-fri-text: #0b5f80;
}
* { box-sizing: border-box; }
html { font-size: 18px; }
body {
  margin: 0;
  background: var(--bg);
  color: var(--text);
  font-family: "Noto Sans Thai", "Sarabun", "TH Sarabun New", -apple-system, BlinkMacSystemFont,
    "Segoe UI", system-ui, sans-serif;
  line-height: 1.4;
}
.container { max-width: 760px; margin: 0 auto; padding: 14px 12px 48px; }

header.course-header {
  padding: 14px 2px 16px;
  border-bottom: 2px solid var(--primary);
  margin-bottom: 10px;
}
header.course-header .header-brand {
  font-size: 1.05rem; font-weight: 800; color: var(--primary);
  letter-spacing: .02em; text-transform: uppercase; margin-bottom: 4px;
}
header.course-header .header-program { font-size: 1.6rem; font-weight: 700; color: var(--text); line-height: 1.35; }
header.course-header .period { font-size: 1.25rem; font-weight: 600; color: var(--text); margin-top: 6px; }

.legend {
  display: flex; flex-wrap: wrap; gap: 6px;
  margin-bottom: 14px; font-size: .85rem;
}

.week-div {
  font-size: .88rem; font-weight: 700; color: var(--primary);
  margin: 16px 0 4px; text-transform: uppercase; letter-spacing: .03em;
}
.week-div:first-child { margin-top: 0; }

.day { margin-bottom: 4px; }
/* department tag inside a site-visit topic (ORTHO / GEN / EYE / …) */
.dept {
  color: var(--sitevisit);
  font-weight: 800;
  letter-spacing: .02em;
  white-space: nowrap;
}
.wg-topic .dept { text-decoration: underline; text-underline-offset: 2px; }
.day.holiday .day-head {
  color: var(--muted);
  font-weight: 600;
  background: color-mix(in srgb, var(--card) 55%, transparent);
  border-style: dashed;
}
.holiday-row {
  padding: 8px 12px;
  font-size: .85rem;
  color: var(--muted);
  text-align: center;
  background: color-mix(in srgb, var(--card) 35%, transparent);
  border-radius: 6px;
  margin-top: 2px;
}
.day-head {
  display: flex; align-items: center; justify-content: space-between; gap: 8px;
  font-size: .96rem; font-weight: 700;
  background: var(--card);
  border-radius: 6px;
  padding: 4px 8px;
  margin-top: 6px;
  position: sticky; top: 0;
  border: 1px solid var(--border);
}
.day-week-link {
  flex: 0 0 auto;
  font-family: inherit;
  font-size: .72rem;
  font-weight: 600;
  color: #fff;
  background: var(--primary);
  border: none;
  border-radius: 999px;
  padding: 4px 10px;
  cursor: pointer;
  white-space: nowrap;
}
.day-week-link:hover { opacity: .88; }

.day.today {
  border-left: 3px solid var(--today);
  background: var(--today-light);
  border-radius: 6px;
  padding: 2px 0 4px 6px;
  margin-left: -6px;
}
.day.today .day-head {
  background: var(--today-light);
  border-color: var(--today);
  color: var(--today-text);
  position: sticky; top: 0;
}
.today-badge {
  display: inline-block;
  margin-left: 6px;
  font-size: .76rem;
  font-weight: 700;
  color: #fff;
  background: var(--today);
  padding: 1px 7px;
  border-radius: 999px;
  vertical-align: middle;
}

.row {
  display: block;
  padding: 5px 8px;
  border-bottom: 1px solid var(--border);
  font-size: .96rem;
}
.row:last-child { border-bottom: none; }

.row-main {
  display: flex;
  align-items: flex-start;
  gap: 8px;
}

.row .time {
  flex: 0 0 7.5em;
  flex-shrink: 0;
  font-weight: 600;
  color: var(--primary);
  font-variant-numeric: tabular-nums;
  font-size: .9rem;
  white-space: nowrap;
  min-width: 0;
}
.row .unit {
  font-size: .8rem;
  color: var(--muted);
  background: #eef2f7;
  border-radius: 4px;
  padding: 1px 4px;
  margin-right: 4px;
}
.row-body {
  flex: 1 1 auto;
  min-width: 0;
  display: flex;
  flex-direction: column;
  gap: 1px;
}
.topic-line {
  display: flex;
  align-items: baseline;
  gap: 6px;
}
.row .topic { flex: 1 1 auto; min-width: 0; }
.row .who { display: block; font-size: .88rem; color: var(--muted); min-width: 0; }
.row .materials {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}
.doc-chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: .78rem;
  color: var(--primary);
  background: var(--primary-light);
  border: 1px solid var(--primary);
  border-radius: 999px;
  padding: 1px 8px;
  text-decoration: none;
  white-space: nowrap;
  line-height: 1.6;
}
.doc-chip:hover { text-decoration: underline; }
.row .pill {
  margin-left: auto;
  align-self: flex-start;
  flex: 0 0 auto;
  font-size: .8rem;
  font-weight: 600;
  padding: 2px 7px;
  border-radius: 999px;
  white-space: nowrap;
}

.row.cancelled { opacity: .65; }
.row.cancelled .topic { text-decoration: line-through; color: var(--muted); }
.row.cancelled .who { text-decoration: line-through; }

.fmt-onsite    { background: var(--primary-light); color: var(--primary); }
.fmt-hybrid    { background: var(--hybrid-light);   color: var(--hybrid); }
.fmt-online    { background: var(--online-light);   color: var(--online); }
.fmt-selfstudy { background: var(--selfstudy-light);color: var(--selfstudy); }
.fmt-exam      { background: var(--exam-light);     color: var(--exam); }
.fmt-clinical  { background: var(--clinical-light); color: var(--clinical); }
.fmt-sitevisit { background: var(--sitevisit-light);color: var(--sitevisit); }
.fmt-cancelled { background: #f0f0f0; color: #9ca3af; }

.homework { margin-top: 26px; }
.homework h2 {
  font-size: 1.18rem; border-bottom: 2px solid var(--primary);
  padding-bottom: 6px; margin: 0 0 10px;
}
.hw-table-wrap { overflow-x: auto; }
table { width: 100%; border-collapse: collapse; font-size: .92rem; background: var(--card); }
th, td { border: 1px solid var(--border); padding: 6px 8px; text-align: left; vertical-align: top; }
th { background: var(--primary-light); color: var(--primary); font-size: .88rem; }
table a { color: var(--primary); }

.hw-notes { margin: 10px 0 0; padding-left: 18px; font-size: .88rem; color: var(--muted); }
.hw-notes li { margin-top: 4px; }

footer.page-footer {
  text-align: center; color: var(--muted); font-size: .85rem; margin-top: 24px;
}

@media (max-width: 620px) {
  html { font-size: 17px; }
  .row-main {
    flex-direction: column;
    align-items: stretch;
    gap: 3px;
  }
  .row .time {
    flex: 0 0 auto;
    font-size: .85rem;
    font-weight: 600;
  }
  .row .topic { flex: 1 1 auto; }
}

.fab-today {
  position: fixed;
  right: 16px;
  bottom: calc(16px + env(safe-area-inset-bottom, 0px));
  z-index: 40;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 46px;
  min-width: 46px;
  padding: 0 16px;
  border: none;
  border-radius: 999px;
  background: var(--today);
  color: #fff;
  font-family: inherit;
  font-size: .9rem;
  font-weight: 700;
  box-shadow: 0 4px 14px rgba(0, 0, 0, .28);
  cursor: pointer;
  opacity: 0;
  visibility: hidden;
  transform: translateY(10px);
  transition: opacity .25s ease, transform .25s ease, visibility .25s step-end;
}
.fab-today.show {
  opacity: 1;
  visibility: visible;
  transform: translateY(0);
  transition: opacity .25s ease, transform .25s ease, visibility .25s step-start;
}
.fab-today:active { transform: scale(.94); }
.fab-today .fab-icon { font-size: 1.15rem; line-height: 1; }

.fab-top {
  position: fixed;
  right: 16px;
  bottom: calc(16px + env(safe-area-inset-bottom, 0px) + 56px);
  z-index: 41;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 44px;
  height: 44px;
  padding: 0;
  border: none;
  border-radius: 50%;
  background: var(--primary);
  color: #fff;
  box-shadow: 0 4px 14px rgba(0, 0, 0, .26);
  cursor: pointer;
  opacity: 0;
  visibility: hidden;
  transform: translateY(10px);
  transition: opacity .25s ease, transform .25s ease, visibility .25s step-end;
}
.fab-top.show {
  opacity: 1;
  visibility: visible;
  transform: translateY(0);
  transition: opacity .25s ease, transform .25s ease, visibility .25s step-start;
}
.fab-top:active { transform: scale(.92); }
body.docs-mode .fab-top { bottom: calc(16px + env(safe-area-inset-bottom, 0px)); }

.eval-modal { position: fixed; inset: 0; z-index: 60; display: flex; align-items: center; justify-content: center;
  padding: 18px; background: rgba(12, 20, 38, .55); backdrop-filter: blur(2px); }
.eval-modal[hidden] { display: none; }
.eval-card { position: relative; width: min(420px, 100%); background: var(--card); border-radius: 18px;
  padding: 26px 22px 18px; box-shadow: 0 20px 50px rgba(15, 23, 42, .35); text-align: center; }
.eval-card h2 { margin: 0 0 8px; padding: 0 34px; font-size: 1.25rem; color: var(--text); }
.eval-card p { margin: 0 0 18px; color: var(--muted); font-size: .92rem; line-height: 1.6; }
.eval-x { position: absolute; top: 12px; right: 12px; width: 40px; height: 40px; border: 1.5px solid #d7dee9;
  border-radius: 50%; background: #fff; color: #33415c; font-size: 19px; font-weight: 700; line-height: 1;
  display: inline-flex; align-items: center; justify-content: center; cursor: pointer;
  box-shadow: 0 2px 8px rgba(15, 23, 42, .14); transition: background .15s, transform .15s, box-shadow .15s; }
.eval-x:hover { background: #eef2f8; box-shadow: 0 4px 12px rgba(15, 23, 42, .2); }
.eval-x:active { transform: scale(.94); }
.eval-actions { display: flex; justify-content: center; }
.eval-go { display: inline-flex; align-items: center; justify-content: center; min-height: 46px; padding: 0 28px;
  border-radius: 12px; background: var(--eval); color: #fff; font-weight: 700; text-decoration: none; }
.eval-noshow { display: inline-flex; align-items: center; gap: 6px; margin-top: 14px; color: var(--muted); font-size: .82rem; }
.fab-eval {
  position: fixed;
  right: 16px;
  bottom: calc(16px + env(safe-area-inset-bottom, 0px) + 128px);
  z-index: 42;
  display: inline-flex;
  align-items: center;
  gap: 6px;
  height: 46px;
  padding: 0 16px;
  border: none;
  border-radius: 999px;
  background: var(--eval);
  color: #fff;
  font-family: inherit;
  font-size: .9rem;
  font-weight: 700;
  text-decoration: none;
  box-shadow: 0 4px 14px rgba(249, 115, 22, .40);
  cursor: pointer;
}
.fab-eval:active { transform: scale(.94); }
"""

# Doc-chip CSS lives inside the CSS block above (kept intact for easy
# re-enabling); strip it out at build time while DOC_CHIPS is False.
_DOC_CHIP_CSS_RULES = """.row .materials {
  display: flex;
  flex-wrap: wrap;
  gap: 4px;
  margin-top: 2px;
}
.doc-chip {
  display: inline-flex;
  align-items: center;
  gap: 3px;
  font-size: .78rem;
  color: var(--primary);
  background: var(--primary-light);
  border: 1px solid var(--primary);
  border-radius: 999px;
  padding: 1px 8px;
  text-decoration: none;
  white-space: nowrap;
  line-height: 1.6;
}
.doc-chip:hover { text-decoration: underline; }
"""

if not DOC_CHIPS:
    CSS = CSS.replace(_DOC_CHIP_CSS_RULES, "")
    CSS = CSS.replace('\n    ".    materials materials";', "")
    CSS = CSS.replace('\n      "materials materials";', "")

GRID_CSS = """
/* แท็บย่อย (รายวัน / ตารางรายสัปดาห์) — ทรงที่คั่นหนังสือ แนบกับเนื้อหาด้านล่าง */
.view-toggle {
  display: flex; gap: 6px; align-items: flex-end;
  margin: 6px 0 12px; padding: 0 6px 0; position: relative; z-index: 2;
  border-bottom: 1px solid var(--border);
}
.view-tab {
  flex: 1 1 0;
  font-family: inherit;
  font-size: .92rem;
  font-weight: 700;
  padding: 9px 10px 11px;
  border: 1px solid var(--border); border-bottom: none;
  border-radius: 12px 12px 0 0;
  background: #e9edf3;
  color: var(--muted);
  box-shadow: inset 0 -7px 9px -9px rgba(0, 0, 0, .28);
  cursor: pointer; margin-bottom: -1px;
  transition: background .18s ease, color .18s ease, box-shadow .18s ease;
}
.view-tab:hover { background: #eef2f7; }
.view-tab.active {
  background: var(--card);
  color: var(--primary);
  border-top: 3px solid var(--primary);
  border-bottom: 1px solid var(--card);
  margin-bottom: -1px;
  box-shadow: 0 -2px 6px -3px rgba(37, 99, 235, .35);
}
.view-panel-hidden { display: none; }

.week-grid { margin-bottom: 22px; }
.week-grid-title {
  font-size: .88rem; font-weight: 700; color: var(--primary);
  margin: 0 0 6px; text-transform: uppercase; letter-spacing: .03em;
}
/* Current week: solid-green highlight so it's obvious where "now" is. */
.week-grid.wg-current .week-grid-title {
  display: inline-block;
  background: var(--today);
  color: #fff;
  padding: 5px 12px;
  border-radius: 8px;
  margin-bottom: 8px;
  box-shadow: 0 1px 4px rgba(22, 101, 52, .35);
}
.week-grid.wg-current .week-grid-title::after {
  content: ' · สัปดาห์นี้';
  font-weight: 600; font-size: .72rem; opacity: .92;
}
.week-grid.wg-current .grid-scroll {
  border: 2px solid var(--today);
  box-shadow: 0 2px 10px rgba(22, 101, 52, .18);
}
.grid-scroll { overflow-x: auto; border: 1px solid var(--border); border-radius: 8px; }
.wgrid {
  display: grid;
  grid-template-columns: 52px repeat(18, minmax(36px, 1fr)) 30px;
  grid-auto-rows: minmax(40px, auto);
  background: var(--card);
  min-width: 0;
}
.wg-corner {
  position: sticky; left: 0; z-index: 2;
  background: var(--card);
  border-bottom: 1px solid var(--border);
  border-right: 1px solid var(--border);
}
.wg-hour {
  display: flex; align-items: center; justify-content: space-between;
  font-size: .68rem; font-weight: 600; color: var(--muted);
  padding: 3px 4px 3px 5px;
  border-bottom: 1px solid var(--border);
  border-left: 1px solid var(--border);
  white-space: nowrap;
  overflow: hidden;
}
.wg-hour-end {
  display: flex; align-items: center; justify-content: flex-start;
  font-size: .66rem; font-weight: 600; color: var(--muted);
  padding: 3px 0 3px 3px; border-bottom: 1px solid var(--border);
  border-left: 1px solid var(--border); white-space: nowrap;
}
.wg-hour:last-of-type { border-right: 0; }
.wg-tail { border-left: 1px solid transparent; }
.wg-daylabel {
  position: sticky; left: 0; z-index: 2;
  display: flex; align-items: center;
  font-size: .8rem; font-weight: 700;
  padding: 4px 6px;
  border-bottom: 1px solid var(--border);
  border-right: 1px solid var(--border);
}
.wg-daylabel.wg-today { outline: 2px solid var(--today); outline-offset: -2px; }
.wg-link-flash {
  outline: 2px solid var(--today); outline-offset: -2px;
  animation: wg-link-pulse 1.5s ease-out;
}
@keyframes wg-link-pulse {
  0% { background-color: #fff3a0; }
  100% { background-color: transparent; }
}
.wg-free {
  background: repeating-linear-gradient(45deg, #eef0f3, #eef0f3 6px, #e6e8ec 6px, #e6e8ec 12px);
  border-bottom: 1px solid var(--border);
  border-left: 1px solid var(--border);
}
.wg-session {
  display: block;
  padding: 3px 5px;
  border-bottom: 1px solid var(--border);
  border-left: 1px solid var(--border);
  overflow: hidden;
  font-size: .74rem;
  line-height: 1.2;
  cursor: pointer;
}
.wg-topic {
  display: -webkit-box;
  -webkit-line-clamp: 2;
  -webkit-box-orient: vertical;
  overflow: hidden;
  font-weight: 600;
}
.wg-meta {
  display: flex; gap: 4px; align-items: baseline;
  margin-top: 1px;
  font-size: .68rem; opacity: .85;
  overflow: hidden; white-space: nowrap; text-overflow: ellipsis;
}
.wg-room { opacity: .75; }
.wg-cancelled { opacity: .55; }
.wg-cancelled .wg-topic { text-decoration: line-through; }

.wg-mon.wg-session, .wg-mon.wg-daylabel { background: var(--grid-mon); color: var(--grid-mon-text); }
.wg-tue.wg-session, .wg-tue.wg-daylabel { background: var(--grid-tue); color: var(--grid-tue-text); }
.wg-wed.wg-session, .wg-wed.wg-daylabel { background: var(--grid-wed); color: var(--grid-wed-text); }
.wg-thu.wg-session, .wg-thu.wg-daylabel { background: var(--grid-thu); color: var(--grid-thu-text); }
.wg-fri.wg-session, .wg-fri.wg-daylabel { background: var(--grid-fri); color: var(--grid-fri-text); }

@media (max-width: 620px) {
  .wgrid { grid-template-columns: 48px repeat(18, minmax(32px, 1fr)); min-width: 680px; }
  .wg-topic, .wg-meta { font-size: .66rem; }
}

.wg-modal-backdrop {
  position: fixed; inset: 0;
  background: rgba(15, 23, 42, .55);
  backdrop-filter: blur(2px);
  z-index: 60;
  display: none;
  align-items: center; justify-content: center;
  padding: 16px;
}
.wg-modal-backdrop.show { display: flex; }
.wg-modal-card {
  position: relative;
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 12px;
  box-shadow: 0 20px 50px rgba(15, 23, 42, .35);
  max-width: 420px;
  width: 100%;
  padding: 20px 20px 18px;
  white-space: normal;
}
.wg-modal-close {
  position: absolute; top: 10px; right: 10px;
  width: 28px; height: 28px;
  border: none; border-radius: 999px;
  background: transparent;
  color: var(--muted);
  font-size: 1rem; line-height: 1;
  cursor: pointer;
  display: flex; align-items: center; justify-content: center;
}
.wg-modal-close:hover { background: var(--primary-light); color: var(--primary); }
.wg-modal-time {
  font-size: 1.05rem; font-weight: 700; color: var(--primary);
  margin: 0 0 8px;
}
.wg-modal-topic {
  font-size: 1.05rem; font-weight: 700;
  margin: 0 0 10px;
  line-height: 1.4;
}
.wg-modal-topic.wg-modal-cancelled { text-decoration: line-through; color: var(--muted); }
.wg-modal-pills { display: flex; gap: 6px; flex-wrap: wrap; margin: 0 0 12px; }
.wg-modal-pills .pill {
  font-size: .8rem; font-weight: 600;
  padding: 2px 9px;
  border-radius: 999px;
  white-space: nowrap;
}
.wg-modal-row {
  font-size: .88rem; color: var(--muted);
  margin: 0 0 4px;
  display: flex; gap: 6px;
}
.wg-modal-row .wg-modal-label { font-weight: 600; color: inherit; min-width: 64px; flex: 0 0 auto; }
.wg-modal-row .wg-modal-value { color: #1f2937; }

@media (max-width: 480px) {
  .wg-modal-card { padding: 16px 16px 14px; width: auto; }
}
"""

DOCS_CSS = """
/* ===== แท็บหลัก: ตารางเรียน | เอกสารรายวิชา ===== */
:root { --docs: #0f766e; --docs-light: #ccfbf1; }
/* แท็บหลัก ออกแบบเป็น "ที่คั่นหนังสือ/แท็บแฟ้ม" — แท็บที่เลือกจะแนบสนิทกับเนื้อหาด้านล่าง */
.main-tabs {
  display: flex; gap: 6px; align-items: flex-end;
  margin: 6px 0 0; padding: 0 6px; position: relative; z-index: 2;
}
.main-tab {
  flex: 1 1 0; text-align: center;
  display: flex; align-items: center; justify-content: center; gap: 6px;
  font-family: inherit; font-weight: 700; font-size: 0.92rem;
  padding: 10px 10px 12px;
  border: 1px solid var(--border); border-bottom: none;
  border-radius: 14px 14px 0 0;
  background: #e9edf3; color: var(--muted);
  box-shadow: inset 0 -7px 9px -9px rgba(0, 0, 0, .28);
  cursor: pointer; margin-bottom: -1px;
  transition: background .18s ease, color .18s ease, box-shadow .18s ease;
}
.main-tab:hover { background: #eef2f7; }
.main-tab[data-main="schedule"].active {
  background: var(--card); color: var(--primary);
  border-top: 3px solid var(--primary);
  box-shadow: 0 -2px 6px -3px rgba(37, 99, 235, .35);
}
.main-tab[data-main="docs"].active {
  background: var(--card); color: var(--docs);
  border-top: 3px solid var(--docs);
  box-shadow: 0 -2px 6px -3px rgba(15, 118, 110, .35);
}
.main-panel {
  background: var(--card);
  border: 1px solid var(--border);
  border-radius: 0 14px 14px 14px;
  padding: 14px 12px 18px;
  position: relative; z-index: 1;
}
/* the friendship book brings its own surface: the iframe touches the card edges */
#friendsMain { padding: 0; overflow: hidden; border-radius: 0 14px 14px 14px; }
#friendsMain .friends-frame { overflow: hidden; border-radius: 0 14px 14px 14px; }
#friendsMain .friends-frame iframe { display: block; }
.main-panel-hidden { display: none !important; }
/* ===== แท็บสมุดเพื่อน (Friendship) ===== */
.main-tabs { align-items: stretch; }
.main-tab[data-main="friends"].active {
  background: var(--card); color: #e11d48;
  border-top: 3px solid #e11d48;
  box-shadow: 0 -2px 6px -3px rgba(225, 29, 72, .35);
}
.friends-card { max-width: 720px; margin: 10px auto; padding: 0; text-align: center; }
.friends-bar { display: flex; align-items: center; justify-content: space-between; gap: 10px;
  padding: 2px 2px 10px; font-size: .9rem; color: var(--muted); flex-wrap: wrap; }
.friends-bar-title { font-weight: 600; }
.friends-open { color: var(--primary); font-weight: 700; text-decoration: none; white-space: nowrap; }
.friends-open:hover { text-decoration: underline; }
.friends-frame iframe { display: block; width: 100%; height: min(78vh, 880px); min-height: 540px;
  border: 0; border-radius: 0; background: #fff; }
.friends-frame.fs { position: fixed; inset: 0; z-index: 9999; background: #060c1a; padding: 0; }
.friends-frame.fs iframe { height: 100vh; min-height: 0; border: 0; border-radius: 0; }
body.friends-fs { overflow: hidden; }
body.eval-open { overflow: hidden; }
/* the floating "ประเมินหลักสูตร" button used to sit on top of the friendship book */
body.friends-mode .fab-eval { display: none; }
/* .main-panel creates a stacking context (z-index:1), so the expanded frame must
   lift the panel itself above the tabs, and the tabs are hidden while it is open. */
body.friends-fs #friendsMain { z-index: 9999; }
body.friends-fs .main-tabs { display: none; }
@media (max-width: 620px) { .friends-frame iframe { height: 72vh; min-height: 460px; } }
.friends-emoji { font-size: 2.4rem; line-height: 1; }
.friends-title { font-size: 1.3rem; margin: 10px 0 8px; color: var(--text); }
.friends-lead { color: var(--muted); font-size: .95rem; margin: 0 auto 18px; max-width: 54ch; }
.friends-btn { display: inline-block; background: #ff5c7a; color: #fff; font-weight: 700;
  text-decoration: none; padding: 14px 22px; border-radius: 14px; font-size: 1rem; }
.friends-btn:hover { background: #f43f5e; }
.friends-points { text-align: left; margin: 20px auto 0; padding-left: 1.2em;
  color: var(--muted); font-size: .9rem; max-width: 54ch; }
.friends-points li { margin: 6px 0; }
@media (max-width: 620px) {
  /* แท็บแคบ: ไอคอนอยู่บน ข้อความอยู่ใต้ ไอคอน+ข้อความกึ่งกลางแท็บทั้งคู่ */
  .main-tab { flex-direction: column; gap: 3px; padding: 9px 6px 11px; line-height: 1.25; text-align: center; }
  .main-tab > .cal-ico { width: 1.5em; height: 1.5em; }
  .main-tab > .tab-ico { font-size: 1.15em; line-height: 1; }
  .h8 { position: relative; display: inline-flex; align-items: center; justify-content: center; width: 20px; height: 18px; color: #e11d48; vertical-align: -2px; }
  .h8 svg { width: 20px; height: 18px; display: block; }
  .h8 b { position: absolute; top: 3px; left: 0; right: 0; text-align: center; font: 700 9px/1 "Pixelify Sans", ui-monospace, monospace;
    color: #fff; letter-spacing: .2px; }
  .h8 b:empty { display: none; }
}
body.docs-mode #fabToday { display: none; }
.docs-toolbar { display: flex; flex-wrap: wrap; gap: 8px; align-items: center; margin: 0 0 14px; }
.docs-chips {
  display: flex; gap: 6px; flex-wrap: wrap; align-items: flex-end;
  flex: 1 1 100%;
  border-bottom: 1px solid var(--border);
}
/* ชิปกรอง (ทั้งหมด / สอบครั้งที่ 1 / สอบครั้งที่ 2) — ทรงที่คั่นหนังสือเช่นกัน */
.chip { border: 1px solid var(--border); border-bottom: none; border-radius: 12px 12px 0 0;
  background: #e9edf3; color: var(--muted); font-family: inherit; font-weight: 700; font-size: 0.8rem;
  padding: 8px 14px 10px; cursor: pointer; margin-bottom: -1px;
  box-shadow: inset 0 -7px 9px -9px rgba(0, 0, 0, .28);
  transition: background .18s ease, color .18s ease, box-shadow .18s ease; }
.chip:hover { background: #eef2f7; }
.chip.active { background: var(--card); color: var(--docs); border-top: 3px solid var(--docs);
  border-bottom: 1px solid var(--card); margin-bottom: -1px;
  box-shadow: 0 -2px 6px -3px rgba(15, 118, 110, .35); }
/* ทางลัดสาขาย่อย (Case Study) — dropdown */
.docs-sub-select { flex: 0 1 auto; padding: 8px 12px; border: 1px solid var(--border);
  border-radius: 10px; background: var(--card); color: var(--text); font-family: inherit;
  font-size: 0.85rem; font-weight: 700; -webkit-appearance: none; appearance: none;
  background-image: linear-gradient(45deg, transparent 50%, var(--docs) 50%), linear-gradient(135deg, var(--docs) 50%, transparent 50%);
  background-position: calc(100% - 16px) 50%, calc(100% - 11px) 50%;
  background-size: 5px 5px, 5px 5px; background-repeat: no-repeat; padding-right: 30px; }
.docs-sub-select[hidden] { display: none; }
.doc-num { flex: none; display: inline-flex; align-items: center; justify-content: center;
  min-width: 26px; height: 22px; padding: 0 7px; border-radius: 6px; background: var(--docs-light);
  color: var(--docs); font-size: 0.76rem; font-weight: 800; font-variant-numeric: tabular-nums; }
/* Case Study — ชื่อเต็มบรรทัด ปุ่มไฟล์อยู่บรรทัดล่าง */
.doc-row.case-row { display: flex; flex-direction: column; align-items: stretch; gap: 6px; }
.doc-row.case-row .doc-main { width: 100%; }
.doc-row.case-row .doc-line { display: block; }
.doc-row.case-row .doc-line > * { display: inline-block; vertical-align: middle; margin-right: 8px; }
.doc-row.case-row .doc-name { display: block; font-size: 0.92rem; line-height: 1.4; margin: 4px 0 0; }
.doc-foot { display: flex; align-items: center; justify-content: space-between; gap: 10px; width: 100%; }
.doc-foot .doc-actions { flex-wrap: wrap; justify-content: flex-end; margin-left: auto; }
.docs-search { flex: 1 1 160px; min-width: 140px; padding: 9px 12px; border: 1px solid var(--border);
  border-radius: 10px; font-family: inherit; font-size: 0.85rem; background: var(--card); color: var(--text); }
.docs-count { font-size: 0.78rem; color: var(--muted); width: 100%; }
.docs-group-title { font-size: 0.8rem; font-weight: 800; color: var(--muted); margin: 14px 2px 8px; }
/* รายการเอกสารแบบเส้น (line form) — แถวเดียวต่อวิชา */
.docs-list { display: block; background: var(--card); border: 1px solid var(--border); border-radius: 12px; overflow: hidden; }
.doc-row { display: flex; align-items: center; gap: 10px; padding: 9px 12px;
  border-bottom: 1px solid var(--border); background: var(--card); }
.doc-row:last-child { border-bottom: none; }
.doc-row:hover { background: #f7f9fc; }
.doc-row.pending { background: var(--docs-light); }
.doc-row.flash { box-shadow: inset 0 0 0 2px var(--docs); }
.doc-main { flex: 1 1 auto; min-width: 0; }
.doc-line { display: flex; align-items: baseline; gap: 8px; flex-wrap: wrap; }
.doc-name { font-weight: 700; font-size: 0.88rem; line-height: 1.35; }
.doc-group { flex-shrink: 0; background: var(--docs-light); color: var(--docs); font-size: 0.68rem; font-weight: 700;
  padding: 2px 8px; border-radius: 999px; white-space: nowrap; }
.doc-badge { flex-shrink: 0; background: var(--primary-light); color: var(--primary); font-size: 0.66rem; font-weight: 700;
  padding: 2px 8px; border-radius: 999px; white-space: nowrap; border: 1px solid var(--border); }
.doc-badge.exam1 { background: #eef2ff; color: #3730a3; border-color: #c7d2fe; }
.doc-badge.exam2 { background: var(--exam-light); color: var(--exam); border-color: #fca5a5; }
.doc-meta { font-size: 0.74rem; color: var(--muted); }
.doc-slot { display: inline-flex; align-items: center; justify-content: center; flex: none;
  width: 26px; height: 26px; border-radius: 999px; background: var(--docs-light); color: var(--docs);
  font-size: 0.78rem; font-weight: 800; font-variant-numeric: tabular-nums; }
.doc-row.slot-row { padding: 7px 12px; }
.doc-row.expandable { cursor: pointer; }
.doc-caret { flex: none; color: var(--docs); font-size: 0.62rem; transition: transform .2s ease; }
.doc-row.open .doc-caret { transform: rotate(180deg); }
.doc-extra { display: none; margin-top: 5px; font-size: 0.76rem; color: var(--muted); line-height: 1.45; }
.doc-row.open .doc-extra { display: block; }
.doc-extra-label { color: var(--docs); font-weight: 700; }
.doc-extra-desc { color: var(--text); margin-bottom: 3px; }
.doc-row.slot-row .doc-line { align-items: center; gap: 10px; }
.doc-row.pending .doc-main { display: flex; align-items: center; gap: 10px; }
.doc-actions { display: flex; flex-wrap: nowrap; gap: 6px; flex: 0 0 auto; }
.doc-btn { display: inline-flex; align-items: center; gap: 4px; background: var(--docs); color: #fff;
  font-size: 0.76rem; font-weight: 700; text-decoration: none; padding: 7px 11px; border-radius: 9px; white-space: nowrap; }
@media (max-width: 520px) {
  .docs-toolbar { display: block; }
  .docs-search { width: 100%; }
  /* 7 ชิป → เต็ม 2 แถว: แถวบน 4 ตัว (span 3) แถวล่าง 3 ตัว (span 4) บนกริด 12 คอลัมน์ */
  .docs-chips { display: grid; grid-template-columns: repeat(12, minmax(0, 1fr)); gap: 4px; align-items: stretch; width: 100%; }
  .docs-chips .chip { grid-column: span 3; width: 100%; min-width: 0; margin-bottom: 0; padding: 7px 2px 9px; text-align: center; font-size: 0.68rem; white-space: nowrap; }
  .docs-chips .chip:nth-child(n+5) { grid-column: span 4; }
  .doc-row { display: grid; grid-template-columns: minmax(0, 1fr) auto; gap: 6px 10px; align-items: center; padding: 10px 12px; }
  .doc-actions { gap: 4px; }
  .doc-actions .doc-btn { padding: 6px 8px; font-size: 0.72rem; }
  .doc-row.pending { display: flex; align-items: center; gap: 10px; padding: 8px 12px; }
  .doc-row.pending .doc-main { flex: 1 1 auto; width: auto; }
  .doc-row.pending .doc-actions { flex: 0 0 auto; justify-self: end; }
  .doc-row.slot-row { padding: 7px 12px; }
  .doc-main { width: 100%; }
  .doc-line { align-items: baseline; flex-wrap: wrap; gap: 6px; }
  .doc-name { flex: 1 1 auto; min-width: 0; font-size: 0.9rem; }
  .doc-group { margin-top: 1px; font-size: 0.68rem; }
  .doc-meta { margin-top: 3px; font-size: 0.77rem; }
  .doc-actions { flex: 0 0 auto; flex-wrap: wrap; justify-content: flex-start; gap: 6px; }
  .doc-btn { padding: 8px 10px; font-size: 0.75rem; }
  /* Case Study บนจอแคบ: ชื่อเต็มบรรทัด ปุ่มไฟล์ลงบรรทัดล่าง */
  .doc-row.case-row, .doc-row.case-row.pending { display: flex; flex-direction: column; align-items: stretch; gap: 6px; }
  .doc-row.case-row .doc-main { width: 100%; }
  .doc-row.case-row .doc-name { width: auto; flex: none; }
  .doc-foot { flex-wrap: wrap; }
  .doc-foot .doc-actions { justify-content: flex-end; }
}
.doc-btn:hover { filter: brightness(0.94); }
"""

CAL_CSS = """
/* ===== ไอคอนปฏิทินบนแท็บ ตารางเรียน — โชว์วันที่ปัจจุบัน (แทนอิโมจิ 📅 ที่ตรึงวันที่ไว้) ===== */
.cal-ico {
  flex: 0 0 auto;
  display: inline-flex; flex-direction: column;
  width: 1.15em; height: 1.15em;
  overflow: hidden;
  border: 1px solid #9f1239; border-radius: 3px; background: #fff;
  box-shadow: 0 1px 2px rgba(15, 23, 42, .18);
}
.cal-ico-head {
  flex: 0 0 42%;
  background: #e11d48; color: #fff;
  font-size: 0.45em; font-weight: 800; line-height: 1;
  letter-spacing: .02em; text-align: center;
  display: flex; align-items: center; justify-content: center;
}
.cal-ico-day {
  flex: 1 1 auto; display: flex; align-items: center; justify-content: center;
  color: #111827; font-size: 0.68em; font-weight: 800; line-height: 1;
  font-variant-numeric: tabular-nums;
}
"""

CSS = CSS + GRID_CSS + DOCS_CSS + CAL_CSS

JS = """
(function () {
  var days = Array.prototype.slice.call(document.querySelectorAll('.day[data-date]'));
  if (!days.length) return;

  var now = new Date();
  var todayStr = now.getFullYear() + '-' +
    String(now.getMonth() + 1).padStart(2, '0') + '-' +
    String(now.getDate()).padStart(2, '0');

  var first = days[0].getAttribute('data-date');
  var last = days[days.length - 1].getAttribute('data-date');

  var target, doHighlight;
  if (todayStr < first) {
    target = days[0];
    doHighlight = false;
  } else if (todayStr > last) {
    target = days[days.length - 1];
    doHighlight = false;
  } else {
    var exact = null, upcoming = null;
    days.forEach(function (sec) {
      var d = sec.getAttribute('data-date');
      if (d === todayStr) exact = sec;
      if (!upcoming && d >= todayStr) upcoming = sec;
    });
    target = exact || upcoming || days[days.length - 1];
    doHighlight = true;
  }

  if (doHighlight && target) {
    // label reflects reality: 'วันนี้' only when there's a real session today,
    // else 'ถัดไป' (next class, e.g. weekend/holiday)
    var label = exact ? 'วันนี้' : 'ถัดไป';
    target.classList.add('today');
    var head = target.querySelector('.day-head-text') || target.querySelector('.day-head');
    if (head && !head.querySelector('.today-badge')) {
      var badge = document.createElement('span');
      badge.className = 'today-badge';
      badge.textContent = label;
      head.appendChild(badge);
    }
    var fabLabel = document.getElementById('fabLabel');
    if (fabLabel) {
      fabLabel.textContent = 'วันนี้';
    }
  }

  if (target) {
    target.scrollIntoView({ behavior: 'smooth', block: 'start' });
  }
})();

(function () {
  var fab = document.getElementById('fabToday');
  if (!fab) return;

  function toggleFab() {
    if (window.scrollY > 300) {
      fab.classList.add('show');
    } else {
      fab.classList.remove('show');
    }
  }
  window.addEventListener('scroll', toggleFab, { passive: true });
  toggleFab();

  fab.addEventListener('click', function () {
    var gridPanel = document.getElementById('gridView');
    var gridActive = gridPanel && !gridPanel.classList.contains('view-panel-hidden');
    var todayStr = (function () {
      var n = new Date();
      return n.getFullYear() + '-' +
        String(n.getMonth() + 1).padStart(2, '0') + '-' +
        String(n.getDate()).padStart(2, '0');
    })();
    if (gridActive) {
      // weekly/grid view: scroll to the week-grid whose Monday matches this week's Monday,
      // so it also works when today is a weekend/holiday (no cell exists for those days).
      var weekGrids = Array.prototype.slice.call(document.querySelectorAll('.week-grid'));
      var targetWeek = null;
      var mondayOfToday = (function () {
        var now = new Date();
        var d = new Date(now.getFullYear(), now.getMonth(), now.getDate());
        d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); // back to Monday (getDay: Sun=0..Sat=6)
        return d.getFullYear() + '-' +
          String(d.getMonth() + 1).padStart(2, '0') + '-' +
          String(d.getDate()).padStart(2, '0');
      })();
      weekGrids.forEach(function (wg) {
        if (targetWeek) return;
        var first = wg.querySelector('.wg-daylabel[data-date]');
        if (first && first.getAttribute('data-date') === mondayOfToday) targetWeek = wg;
      });
      // fallback: week whose span contains today
      if (!targetWeek) {
        weekGrids.forEach(function (wg) {
          if (targetWeek) return;
          var dates = Array.prototype.slice.call(wg.querySelectorAll('.wg-daylabel[data-date]'))
            .map(function (c) { return c.getAttribute('data-date'); })
            .filter(Boolean).sort();
          if (dates.length && todayStr >= dates[0] && todayStr <= dates[dates.length - 1]) targetWeek = wg;
        });
      }
      if (targetWeek) {
        targetWeek.scrollIntoView({ behavior: 'smooth', block: 'start' });
        var c = targetWeek.querySelector('.wg-daylabel[data-date="' + todayStr + '"]');
        if (c) {
          c.classList.add('wg-link-flash');
          setTimeout(function () { c.classList.remove('wg-link-flash'); }, 1500);
        }
      } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    } else {
      var todayEl = document.querySelector('.day.today');
      if (todayEl) {
        todayEl.scrollIntoView({ behavior: 'smooth', block: 'start' });
      } else {
        window.scrollTo({ top: 0, behavior: 'smooth' });
      }
    }
  });
})();

(function () {
  var cells = Array.prototype.slice.call(document.querySelectorAll('.wg-daylabel[data-date]'));
  if (!cells.length) return;

  var now = new Date();
  var todayStr = now.getFullYear() + '-' +
    String(now.getMonth() + 1).padStart(2, '0') + '-' +
    String(now.getDate()).padStart(2, '0');

  cells.forEach(function (cell) {
    if (cell.getAttribute('data-date') === todayStr && cell.getAttribute('data-has-class') === '1') {
      cell.classList.add('wg-today');
    }
  });
})();

(function () {
  // Highlight the current calendar week (the week-grid whose Monday == this week's Monday)
  // with a solid-green style so it's obvious where "now" is in the weekly view.
  var now = new Date();
  var d = new Date(now.getFullYear(), now.getMonth(), now.getDate());
  d.setDate(d.getDate() - ((d.getDay() + 6) % 7)); // back to Monday
  var monday = d.getFullYear() + '-' +
    String(d.getMonth() + 1).padStart(2, '0') + '-' +
    String(d.getDate()).padStart(2, '0');

  var weekGrids = Array.prototype.slice.call(document.querySelectorAll('.week-grid'));
  weekGrids.forEach(function (wg) {
    var first = wg.querySelector('.wg-daylabel[data-date]');
    if (first && first.getAttribute('data-date') === monday) {
      wg.classList.add('wg-current');
    }
  });
})();

(function () {
  var tabs = Array.prototype.slice.call(document.querySelectorAll('.view-tab'));
  var gridView = document.getElementById('gridView');
  var listView = document.getElementById('listView');
  if (!tabs.length || !gridView || !listView) return;

  tabs.forEach(function (btn) {
    btn.addEventListener('click', function () {
      tabs.forEach(function (b) { b.classList.remove('active'); });
      btn.classList.add('active');
      var view = btn.getAttribute('data-view');
      var fabLabel = document.getElementById('fabLabel');
      if (view === 'list') {
        listView.classList.remove('view-panel-hidden');
        gridView.classList.add('view-panel-hidden');
        if (fabLabel) fabLabel.textContent = 'วันนี้';
      } else {
        gridView.classList.remove('view-panel-hidden');
        listView.classList.add('view-panel-hidden');
        if (fabLabel) fabLabel.textContent = 'สัปดาห์นี้';
      }
    });
  });
})();

(function () {
  var links = Array.prototype.slice.call(document.querySelectorAll('.day-week-link'));
  if (!links.length) return;

  var dateIndex = {};
  Array.prototype.slice.call(document.querySelectorAll('.wg-daylabel[data-date]')).forEach(function (cell) {
    dateIndex[cell.getAttribute('data-date')] = cell;
  });

  links.forEach(function (link) {
    link.addEventListener('click', function () {
      var gridTab = document.querySelector('.view-tab[data-view="grid"]');
      if (gridTab) gridTab.click();

      var cell = dateIndex[link.getAttribute('data-date')];
      if (!cell) return;
      var section = cell.closest('.week-grid') || cell;
      section.scrollIntoView({ behavior: 'smooth', block: 'start' });
      cell.classList.add('wg-link-flash');
      setTimeout(function () {
        cell.classList.remove('wg-link-flash');
      }, 1500);
    });
  });
})();

(function () {
  var modal = document.getElementById('wgModal');
  var sessions = Array.prototype.slice.call(document.querySelectorAll('.wg-session'));
  if (!modal || !sessions.length) return;

  var card = modal.querySelector('.wg-modal-card');
  var closeBtn = modal.querySelector('.wg-modal-close');
  var timeEl = modal.querySelector('.wg-modal-time');
  var topicEl = modal.querySelector('.wg-modal-topic');
  var pillsEl = modal.querySelector('.wg-modal-pills');
  var lectRow = modal.querySelector('.wg-modal-row-lecturer');
  var roomRow = modal.querySelector('.wg-modal-row-room');

  function setText(el, text) {
    el.textContent = text || '';
  }

  function openModal(el) {
    var topic = el.getAttribute('data-topic') || '';
    var unit = el.getAttribute('data-unit') || '';
    var lecturer = el.getAttribute('data-lecturer') || '';
    var room = el.getAttribute('data-room') || '';
    var time = el.getAttribute('data-time') || '';
    var fmtClass = el.getAttribute('data-fmt-class') || '';
    var fmtLabel = el.getAttribute('data-fmt-label') || '';
    var cancelled = el.getAttribute('data-cancelled') === '1';

    setText(timeEl, time);
    setText(topicEl, unit ? (unit + ' ' + topic) : topic);
    topicEl.classList.toggle('wg-modal-cancelled', cancelled);

    pillsEl.textContent = '';
    if (cancelled) {
      var cancelPill = document.createElement('span');
      cancelPill.className = 'pill fmt-cancelled';
      cancelPill.textContent = 'เลื่อน';
      pillsEl.appendChild(cancelPill);
    }
    if (fmtLabel) {
      var fmtPill = document.createElement('span');
      fmtPill.className = 'pill' + (fmtClass ? ' ' + fmtClass : '');
      fmtPill.textContent = fmtLabel;
      pillsEl.appendChild(fmtPill);
    }

    lectRow.style.display = lecturer ? '' : 'none';
    setText(lectRow.querySelector('.wg-modal-value'), lecturer);
    roomRow.style.display = room ? '' : 'none';
    setText(roomRow.querySelector('.wg-modal-value'), room);

    modal.classList.add('show');
  }

  function closeModal() {
    modal.classList.remove('show');
  }

  sessions.forEach(function (el) {
    el.addEventListener('click', function () {
      openModal(el);
    });
  });

  modal.addEventListener('click', function () {
    closeModal();
  });
  card.addEventListener('click', function (e) {
    e.stopPropagation();
  });
  closeBtn.addEventListener('click', closeModal);
  document.addEventListener('keydown', function (e) {
    if (e.key === 'Escape' && modal.classList.contains('show')) {
      closeModal();
    }
  });
})();

(function () {
  var btn = document.getElementById('fabTop');
  if (!btn) return;

  function toggleBtn() {
    if (window.scrollY > 320) {
      btn.classList.add('show');
    } else {
      btn.classList.remove('show');
    }
  }
  window.addEventListener('scroll', toggleBtn, { passive: true });
  toggleBtn();

  btn.addEventListener('click', function () {
    window.scrollTo({ top: 0, behavior: 'smooth' });
  });
})();

(function () {
  var headEl = document.getElementById('calIcoHead');
  var dayEl = document.getElementById('calIcoDay');
  if (!headEl || !dayEl) return;
  var MONTHS = ['JAN', 'FEB', 'MAR', 'APR', 'MAY', 'JUN', 'JUL', 'AUG', 'SEP', 'OCT', 'NOV', 'DEC'];
  var now = new Date();
  headEl.textContent = MONTHS[now.getMonth()];
  dayEl.textContent = String(now.getDate());
})();
"""
DOCS_JS = """
(function () {
  var listEl = document.getElementById('docsList');
  var countEl = document.getElementById('docsCount');
  var searchEl = document.getElementById('docsSearch');
  var scheduleMain = document.getElementById('scheduleMain');
  var docsMain = document.getElementById('docsMain');
  var friendsMain = document.getElementById('friendsMain');
  var mainTabs = Array.prototype.slice.call(document.querySelectorAll('.main-tab'));
  var chips = Array.prototype.slice.call(document.querySelectorAll('.docs-chips .chip'));
  if (!listEl || !docsMain || !scheduleMain || typeof DOCS === 'undefined') return;

  var subsEl = document.getElementById('docsSubs');
  var state = { exam: 'all', sub: 'all', q: '' };
  var SUB_ORDER = ['General surgery', 'Orthopaedic surgery', 'Ear-Nose and Throat surgery',
    'Eye surgery', 'Urology surgery', 'Cardiothoracic surgery', 'Neurology surgery', 'Obstetrics surgery'];
  var SUB_SHORT = {
    'General surgery': 'General', 'Orthopaedic surgery': 'Ortho',
    'Ear-Nose and Throat surgery': 'ENT', 'Eye surgery': 'Eye',
    'Urology surgery': 'Urology', 'Cardiothoracic surgery': 'Cardio',
    'Neurology surgery': 'Neuro', 'Obstetrics surgery': 'Obs'
  };

  function subsOf() {
    var out = [], seen = {};
    DOCS.exams.forEach(function (e) {
      if (e.id !== 'case') return;
      e.subjects.forEach(function (s) {
        if (!s.sub || seen[s.sub]) return;
        seen[s.sub] = 1; out.push(s.sub);
      });
    });
    return out.sort(function (a, b) {
      var ia = SUB_ORDER.indexOf(a), ib = SUB_ORDER.indexOf(b);
      if (ia < 0) ia = 99;
      if (ib < 0) ib = 99;
      return ia - ib;
    });
  }

  function renderSubs() {
    if (!subsEl) return;
    if (state.exam !== 'case') {
      subsEl.hidden = true;
      subsEl.innerHTML = '';
      return;
    }
    var caseExam = null;
    DOCS.exams.forEach(function (e) { if (e.id === 'case') caseExam = e; });
    var subjects = caseExam ? caseExam.subjects : [];
    var opts = ['<option value="all">ทุกสาขา (' + subjects.length + ')</option>'];
    subsOf().forEach(function (s) {
      var n = subjects.filter(function (x) { return x.sub === s; }).length;
      opts.push('<option value="' + esc(s) + '">' + esc((SUB_SHORT[s] || s) + ' (' + n + ')') + '</option>');
    });
    subsEl.innerHTML = opts.join('');
    subsEl.value = state.sub;
    subsEl.hidden = false;
  }
  function gcTrack(path) {
    try {
      if (window.goatcounter && typeof window.goatcounter.count === 'function') {
        window.goatcounter.count({ path: path, title: path, event: true });
      }
    } catch (err) {}
  }

  function trackOpen(slug) {
    gcTrack('cqi-open/' + slug);
  }

  function esc(v) {
    return String(v == null ? '' : v)
      .replace(/&/g, '&amp;').replace(/</g, '&lt;').replace(/>/g, '&gt;').replace(/"/g, '&quot;');
  }

  function allSubjects() {
    var out = [];
    DOCS.exams.forEach(function (e) {
      e.subjects.forEach(function (s) { out.push({ exam: e, subj: s }); });
    });
    return out;
  }

  function match(item) {
    if (state.exam !== 'all' && item.exam.id !== state.exam) return false;
    if (state.sub !== 'all' && (item.subj.sub || '') !== state.sub) return false;
    var q = state.q.trim().toLowerCase();
    if (!q) return true;
    var hay = (item.subj.name + ' ' + item.subj.lecturer + ' ' + (item.subj.day || '') + ' ' + (item.subj.qrange || '')).toLowerCase();
    return hay.indexOf(q) !== -1;
  }

  function cardHtml(exam, subj) {
    // ไม่ติดป้ายครั้งที่สอบในแถวแล้ว — ข้อมูลช่วงข้อสอบย้ายไปอยู่ในบรรทัดข้อมูลย่อย
    var badge = '';
    var displayName = subj.name;
    var groupMatch = (exam.id === 'seminar' || exam.id === 'cqi') ? subj.name.match(/\\s*·\\s*(กลุ่ม\\s*\\d+)$/) : null;
    var group = groupMatch ? groupMatch[1] : '';
    if (groupMatch) displayName = subj.name.slice(0, groupMatch.index).trim();
    var isCqi = exam.id === 'cqi';
    var isCase = exam.id === 'case';
    var numHtml = (isCase && subj.num) ? '<span class="doc-num">' + esc(subj.num) + '</span>' : '';
    var subHtml = (isCase && subj.sub) ? '<span class="doc-group">' + esc(SUB_SHORT[subj.sub] || subj.sub) + '</span>' : '';
    var metaSrc = isCqi ? [subj.day] : [subj.day, subj.lecturer, subj.qrange, exam.id === 'exam2' ? subj.qcount : ''];
    var meta = metaSrc.filter(Boolean).join(' · ');
    var extraBits = '';
    if (isCqi && subj.desc) extraBits += '<div class="doc-extra-desc">' + esc(subj.desc) + '</div>';
    if (isCqi && subj.lecturer) extraBits += '<div><span class="doc-extra-label">ที่ปรึกษา</span> ' + esc(subj.lecturer) + '</div>';
    var extra = extraBits ? '<div class="doc-extra">' + extraBits + '</div>' : '';
    var tracked = (exam.id === 'cqi' || exam.id === 'case');
    var actions = subj.docs.map(function (d) {
      var fname = d.tracking || d.url.split('/').pop();
      if (tracked) {
        return '<a class="doc-btn" data-file="' + esc(fname) + '" href="' + esc(d.url) +
          '" target="_blank" rel="noopener">📄 ' + esc(d.label) + '</a>';
      }
      return '<a class="doc-btn" data-goatcounter-click="' + esc(fname) + '" href="' + esc(d.url) +
        '" target="_blank" rel="noopener">📄 ' + esc(d.label) + '</a>';
    }).join('');
    if (!actions) actions = '<span class="doc-meta">ยังไม่มีไฟล์เอกสาร</span>';
    var isSlot = /^\\d+$/.test(displayName) && !(subj.docs && subj.docs.length);
    var hasDocs = !!(subj.docs && subj.docs.length);
    if (isCase) isSlot = !hasDocs;
    var nameHtml = numHtml + (displayName
      ? (isSlot
        ? '<span class="doc-slot">' + esc(displayName) + '</span>'
        : '<span class="doc-name">' + esc(displayName) + '</span>')
      : '');
    var caret = isCqi ? '<span class="doc-caret" aria-hidden="true">▾</span>' : '';
    var rowId = 'doc-' + esc(exam.id + '-' + subj.id);
    var metaHtml = meta ? '<div class="doc-meta">' + esc(meta) + '</div>' : '';
    if (isCase) {
      return '<div class="doc-row case-row' + (subj.status === 'ok' ? '' : ' pending') + '" id="' + rowId + '">' +
        '<div class="doc-main"><div class="doc-line">' + nameHtml + '</div>' + metaHtml + '</div>' +
        '<div class="doc-foot">' + subHtml + '<div class="doc-actions">' + actions + '</div></div></div>';
    }
    return '<div class="doc-row' + (subj.status === 'ok' ? '' : ' pending') + (isSlot ? ' slot-row' : '') + (isCqi ? ' expandable' : '') + '" id="' + rowId + '">' +
      '<div class="doc-main"><div class="doc-line">' + nameHtml + subHtml +
      (group ? '<span class="doc-group">' + esc(group) + '</span>' : '') + badge + caret + '</div>' +
      metaHtml + extra + '</div>' +
      '<div class="doc-actions">' + actions + '</div></div>';
  }

  function render() {
    renderSubs();
    var items = allSubjects().filter(match);
    var withDocs = items.filter(function (i) { return i.subj.status === 'ok'; }).length;
    var unit = (state.exam === 'seminar' || state.exam === 'cqi' || state.exam === 'case' || state.exam === 'all') ? 'รายการ' : 'วิชา';
    if (!items.length) countEl.textContent = 'ไม่พบรายการ';
    else if (!withDocs) countEl.textContent = items.length + ' ' + unit + ' · ยังไม่มีเอกสาร';
    else if (withDocs === items.length) countEl.textContent = items.length + ' ' + unit + ' · มีเอกสารครบ';
    else countEl.textContent = items.length + ' ' + unit + ' · มีเอกสาร ' + withDocs;
    var html = '';
    if (state.exam === 'all') {
      html = DOCS.exams.map(function (e) {
        var sub = items.filter(function (i) { return i.exam.id === e.id; });
        if (!sub.length) return '';
        var gUnit = (e.id === 'seminar' || e.id === 'cqi' || e.id === 'case') ? 'รายการ' : 'วิชา';
        return '<div class="docs-group-title">' + esc(e.label + ' · ' + e.date_label + ' — ' + sub.length + ' ' + gUnit) + '</div>' +
          '<div class="docs-list">' + sub.map(function (i) { return cardHtml(e, i.subj); }).join('') + '</div>';
      }).join('');
    } else {
      html = '<div class="docs-list">' + items.map(function (i) { return cardHtml(i.exam, i.subj); }).join('') + '</div>';
    }
    listEl.innerHTML = html;
  }

  function showMain(which, pushHash) {
    var isDocs = which === 'docs';
    ['schedule', 'docs', 'friends'].forEach(function (name) {
      var panel = name === 'schedule' ? scheduleMain : (name === 'docs' ? docsMain : friendsMain);
      if (panel) panel.classList.toggle('main-panel-hidden', name !== which);
    });
    document.body.classList.toggle('docs-mode', isDocs);
    document.body.classList.toggle('friends-mode', which === 'friends');
    mainTabs.forEach(function (b) {
      b.classList.toggle('active', b.getAttribute('data-main') === which);
    });
    // the book inside the iframe reports its heart total -> tab badge
    window.addEventListener('message', function (e) {
      var d = e.data || {};
      if (typeof d.friendshipHearts !== 'number') return;
      var el = document.getElementById('friendsHeartNum');
      if (!el) return;
      el.textContent = d.friendshipHearts > 99 ? '99+' : String(d.friendshipHearts);
    });
    var fr = document.getElementById('friendsIframe');
    if (fr && !fr.getAttribute('src') && fr.getAttribute('data-src')) {
      fr.setAttribute('src', fr.getAttribute('data-src'));
    }
    // the book lives behind a quick tunnel: if the first load dies (origin restarting),
    // retry once with a fresh query so the tab never stays blank
    if (fr && which === 'friends') {
      clearTimeout(fr._watch);
      fr._watch = setTimeout(function () {
        if (fr._loaded) return;
        var base = (fr.getAttribute('data-src') || '').split('&retry=')[0];
        fr.src = base + (base.indexOf('?') < 0 ? '?' : '&') + 'retry=' + Date.now();
      }, 7000);
      fr.onload = function () { fr._loaded = true; clearTimeout(fr._watch); };
    }
    if (pushHash) {
      var h = which === 'docs' ? ('#docs' + (state.exam === 'all' ? '' : '/' + state.exam))
            : which === 'friends' ? '#friends' : '#schedule';
      if (location.hash !== h) {
        try { history.replaceState(null, '', h); } catch (err) { location.hash = h; }
      }
    }
  }

  function applyHash() {
    var h = (location.hash || '').replace(/^#/, '');
    if (h.indexOf('docs') !== 0) {
      if (h === 'schedule') showMain('schedule', false);
      else if (h === 'friends') showMain('friends', false);
      return;
    }
    var parts = h.split('/');
    var ex = parts[1] || 'all';
    state.exam = (ex === 'exam1' || ex === 'exam2' || ex === 'other' || ex === 'seminar' || ex === 'cqi' || ex === 'case') ? ex : 'all';
    state.sub = 'all';
    chips.forEach(function (c) { c.classList.toggle('active', c.getAttribute('data-exam') === state.exam); });
    render();
    showMain('docs', false);
    if (parts[2]) {
      var el = document.getElementById('doc-' + state.exam + '-' + parts[2]);
      if (el) {
        el.scrollIntoView({ behavior: 'smooth', block: 'center' });
        el.classList.add('flash');
        setTimeout(function () { el.classList.remove('flash'); }, 1600);
      }
    }
  }

  mainTabs.forEach(function (b) {
    b.addEventListener('click', function () { showMain(b.getAttribute('data-main'), true); });
  });

  // ---- course-evaluation popup ----
  (function () {
    var modal = document.getElementById('evalModal');
    if (!modal) return;
    var KEY = 'eval-popup';
    var STORE = 'eval-popup-off';
    var day = new Date().toISOString().slice(0, 10);
    var seen = null, off = null;
    try { seen = localStorage.getItem(KEY); off = localStorage.getItem(STORE); } catch (e) {}
    if (off === '1' || seen === day) return;
    var close = function (remember) {
      modal.hidden = true;
      document.body.classList.remove('eval-open');
      try {
        localStorage.setItem(KEY, day);
        if (remember) localStorage.setItem(STORE, '1');
      } catch (e) {}
    };
    modal.hidden = false;
    document.body.classList.add('eval-open');
    var x = document.getElementById('evalClose');
    var noshow = document.getElementById('evalNoShow');
    if (x) x.addEventListener('click', function () { close(noshow && noshow.checked); });
    modal.addEventListener('click', function (e) { if (e.target === modal) close(noshow && noshow.checked); });
    document.addEventListener('keydown', function (e) { if (e.key === 'Escape' && !modal.hidden) close(noshow && noshow.checked); });
    var go = modal.querySelector('.eval-go');
    if (go) go.addEventListener('click', function () { try { localStorage.setItem(STORE, '1'); } catch (e) {} });
  })();

  // the friendship book asks for a real full-screen view when its cover lightbox opens
  window.addEventListener('message', function (e) {
    var frame = document.getElementById('friendsIframe');
    var wrap = frame && frame.parentNode;
    if (!frame || !wrap || e.source !== frame.contentWindow) return;
    var msg = e.data && e.data.friendshipLightbox;
    if (!msg) return;
    wrap.classList.toggle('fs', msg === 'open');
    document.body.classList.toggle('friends-fs', msg === 'open');
  });

  chips.forEach(function (c) {
    c.addEventListener('click', function () {
      chips.forEach(function (x) { x.classList.remove('active'); });
      c.classList.add('active');
      state.exam = c.getAttribute('data-exam');
      state.sub = 'all';
      render();
      showMain('docs', true);
    });
  });

  if (subsEl) {
    subsEl.addEventListener('change', function () {
      state.sub = subsEl.value || 'all';
      render();
    });
  }

  listEl.addEventListener('click', function (e) {
    var opened = e.target.closest('a.doc-btn[data-file]');
    if (opened) { trackOpen(opened.getAttribute('data-file')); }
    if (e.target.closest('a')) return;
    var row = e.target.closest('.doc-row.expandable');
    if (!row) return;
    row.classList.toggle('open');
  });

  searchEl.addEventListener('input', function () { state.q = searchEl.value; render(); });
  window.addEventListener('hashchange', applyHash);

  render();
  applyHash();
})();
"""


def load_docs():
    """อ่าน docs.json (manifest เอกสารรายวิชา) — ถ้าไม่มีให้คืนโครงว่าง"""
    import os
    path = os.path.join(os.path.dirname(os.path.abspath(__file__)), "docs.json")
    if not os.path.exists(path):
        return {"generated": "", "exams": []}
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def build_html(course, sessions, homework, notes):
    days = with_weekends_holidays(group_by_day(sessions))
    prev_week = ""
    day_blocks = []
    for d in days:
        day_blocks.append(render_day(d, prev_week))
        if d.get("week"):
            prev_week = d["week"]
    days_html = "\n".join(day_blocks)
    grid_html = build_grid_view(sessions)

    period = course.get("period") or {}
    period_html = ""
    if period.get("start") and period.get("end"):
        period_html = f'<div class="period">{esc(thai_date(period["start"]))} – {esc(thai_date(period["end"]))}</div>'

    legend_items = "".join(
        f'<span class="pill {meta["class"]}">{esc(meta["label"])}</span>'
        for meta in FORMAT_META.values()
    ) + '<span class="pill fmt-cancelled">เลื่อน</span>'

    title = "Periop-mu55-schedule"
    homework_html = render_homework(homework, notes)
    docs = load_docs()
    js_all = JS + "\nconst DOCS = " + json.dumps(docs, ensure_ascii=False) + ";\n" + DOCS_JS

    return f"""<!DOCTYPE html>
<html lang="th">
<head>
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="referrer" content="no-referrer">
<title>{esc(title)}</title>
<script data-goatcounter="https://periopmu55.goatcounter.com/count" async src="//gc.zgo.at/count.js"></script>
<style>{CSS}</style>
</head>
<body>
  <div class="container">
    <header class="course-header">
      <div class="header-brand">Periop-mu55-schedule</div>
      <div class="header-program">{esc(course.get('program'))}</div>
      {period_html}
    </header>

    <div class="main-tabs">
      <button type="button" class="main-tab active" data-main="schedule"><span class="cal-ico" aria-hidden="true"><span class="cal-ico-head" id="calIcoHead">—</span><span class="cal-ico-day" id="calIcoDay">–</span></span> ตารางเรียน</button>
      <button type="button" class="main-tab" data-main="docs"><span class="tab-ico" aria-hidden="true">📚</span> เอกสารรายวิชา</button>
      <button type="button" class="main-tab" data-main="friends"><span class="tab-ico" aria-hidden="true"><span class="h8"><svg viewBox="0 0 9 8" shape-rendering="crispEdges"><g fill="currentColor"><rect x="1" y="0" width="2" height="1"/><rect x="4" y="0" width="2" height="1"/><rect x="0" y="1" width="9" height="2"/><rect x="1" y="3" width="7" height="1"/><rect x="2" y="4" width="5" height="1"/><rect x="3" y="5" width="3" height="1"/><rect x="4" y="6" width="1" height="1"/></g></svg><b id="friendsHeartNum">0</b></span></span> Friendship</button>
    </div>

    <div id="scheduleMain" class="main-panel">
      <div class="view-toggle">
        <button type="button" class="view-tab active" data-view="list">รายวัน</button>
        <button type="button" class="view-tab" data-view="grid">ตารางรายสัปดาห์</button>
      </div>

      <div class="legend">{legend_items}</div>

      <div id="gridView" class="view-panel view-panel-hidden">
        {grid_html}
      </div>
      <div id="listView" class="view-panel">
        <main>
          {days_html}
        </main>
      </div>
    </div>

    <div id="docsMain" class="main-panel main-panel-hidden">
      <div class="docs-toolbar">
        <div class="docs-chips">
          <button type="button" class="chip active" data-exam="all">ทั้งหมด</button>
          <button type="button" class="chip" data-exam="exam1">สอบครั้งที่ 1</button>
          <button type="button" class="chip" data-exam="exam2">สอบครั้งที่ 2</button>
          <button type="button" class="chip" data-exam="other">อื่น ๆ</button>
          <button type="button" class="chip" data-exam="seminar">สัมมนา</button>
          <button type="button" class="chip" data-exam="cqi">CQI</button>
          <button type="button" class="chip" data-exam="case">Case Study</button>
        </div>
        <select id="docsSubs" class="docs-sub-select" aria-label="เลือกสาขาย่อย" hidden></select>
        <input id="docsSearch" class="docs-search" type="search" placeholder="ค้นหาวิชา / วิทยากร…">
        <div class="docs-count" id="docsCount"></div>
      </div>
      <div id="docsList"></div>
    </div>

    <div id="friendsMain" class="main-panel main-panel-hidden">
      <div class="friends-frame">
        <iframe id="friendsIframe" data-src="{friends_url()}" title="Friendship สมุดความทรงจำ" loading="lazy" referrerpolicy="no-referrer"></iframe>
      </div>
    </div>
      </div>
    </div>

  </div>
  <button id="fabToday" class="fab-today" type="button" aria-label="วันนี้">
    <span class="fab-icon" aria-hidden="true">👉</span><span id="fabLabel">วันนี้</span>
  </button>
  <div id="evalModal" class="eval-modal" role="dialog" aria-modal="true" aria-labelledby="evalTitle" hidden>
    <div class="eval-card">
      <button type="button" class="eval-x" id="evalClose" aria-label="ปิด">✕</button>
      <h2 id="evalTitle">ประเมินหลักสูตร</h2>
      <p>ช่วยประเมินการเรียนการสอนรุ่นที่ 55 ใช้เวลาประมาณ 2 นาที ความเห็นของทุกคนมีผลกับการปรับปรุงรายวิชา</p>
      <div class="eval-actions">
        <a class="eval-go" href="eval/">ไปประเมิน</a>
      </div>
      <label class="eval-noshow"><input type="checkbox" id="evalNoShow"> ไม่ต้องถามอีกในเครื่องนี้</label>
    </div>
  </div>
  <button id="fabTop" class="fab-top" type="button" aria-label="กลับขึ้นด้านบน" title="กลับขึ้นด้านบน">
    <svg viewBox="0 0 24 24" width="20" height="20" aria-hidden="true" focusable="false">
      <path d="M12 4.6l7.2 7.2-1.8 1.8-4.2-4.2V20h-2.4V9.4l-4.2 4.2-1.8-1.8z" fill="currentColor"/>
    </svg>
  </button>
  <div id="wgModal" class="wg-modal-backdrop">
    <div class="wg-modal-card" role="dialog" aria-modal="true">
      <button type="button" class="wg-modal-close" aria-label="ปิด">✕</button>
      <div class="wg-modal-time"></div>
      <div class="wg-modal-topic"></div>
      <div class="wg-modal-pills"></div>
      <div class="wg-modal-row wg-modal-row-lecturer"><span class="wg-modal-label">อาจารย์</span><span class="wg-modal-value"></span></div>
      <div class="wg-modal-row wg-modal-row-room"><span class="wg-modal-label">ห้อง</span><span class="wg-modal-value"></span></div>
    </div>
  </div>
  <script>{js_all}</script>
</body>
</html>
"""


def main():
    with open("schedule.json", encoding="utf-8") as f:
        data = json.load(f)
    course = data.get("course", {})

    with open("schedule.md", encoding="utf-8") as f:
        md_text = f.read()
    sessions, homework, notes = parse_schedule_md(md_text)

    out = build_html(course, sessions, homework, notes)
    with open("index.html", "w", encoding="utf-8") as f:
        f.write(out)

    print("DONE")


if __name__ == "__main__":
    main()
