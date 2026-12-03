#!/usr/bin/env python3
"""สร้างหน้า index.html ของโฟลเดอร์ slides/cqi และ slides/case จาก docs.json

ใช้เมื่อ: ต้องการหน้าสำหรับแชร์ลิงก์โฟลเดอร์ (GitHub Pages ไม่มี directory listing)
รัน: python3 scripts/build_slides_index.py
ผลลัพธ์: ~/notes/pykhr627/periop-mu55/slides/{cqi,case}/index.html
"""
import json, os, subprocess

HERE = os.path.dirname(os.path.abspath(__file__))
REPO = "/home/kttwatt/notes/pykhr627/periop-mu55"
DOCS = os.path.join(os.path.dirname(HERE), "docs.json")
BASE = "https://kttwatt.github.io/periop-mu55"

PAGES = {
    "cqi": {"title": "CQI / นวัตกรรม รุ่น 55", "sub": "พยคร 627 · ตามตารางนำเสนอ 12–13 พ.ย. 2569"},
    "case": {"title": "Case study เฉพาะราย", "sub": "พยคร 627 · เรียงตามเลขที่ (รหัส − 6911800)"},
}

SUB_SHORT = {
    "General surgery": "General", "Orthopaedic surgery": "Ortho",
    "Ear-Nose and Throat surgery": "ENT", "Eye surgery": "Eye",
    "Urology surgery": "Urology", "Cardiothoracic surgery": "Cardio",
    "Neurology surgery": "Neuro", "Obstetrics surgery": "Obs",
}

TPL = """<!DOCTYPE html>
<html lang="th">
<head>
<meta name="robots" content="noindex, nofollow, noarchive">
<meta name="referrer" content="no-referrer">
<meta charset="UTF-8">
<meta name="viewport" content="width=device-width, initial-scale=1.0">
<title>{title} — พยคร 627 รุ่น 55</title>
<style>
  :root {{ --bg:#f7f9fc; --card:#fff; --teal:#14b8a6; --docs:#0f766e; --ink:#0f172a;
           --muted:#64748b; --border:#e2e8f0; }}
  * {{ box-sizing:border-box; }}
  body {{ margin:0; background:var(--bg); color:var(--ink);
          font-family:"Sarabun","Noto Sans Thai","Segoe UI",system-ui,sans-serif; line-height:1.6;
          -webkit-text-size-adjust:100%; }}
  .wrap {{ max-width:860px; margin:0 auto; padding:26px 16px 60px; }}
  .back {{ display:inline-block; margin-bottom:14px; color:var(--muted); text-decoration:none; font-size:.9rem; }}
  .back:hover {{ color:var(--docs); }}
  h1 {{ font-size:1.45rem; margin:0 0 4px; }}
  .sub {{ color:var(--muted); margin:0 0 20px; font-size:.9rem; }}
  ul.list {{ list-style:none; margin:0; padding:0; }}
  li.row {{ background:var(--card); border:1px solid var(--border); border-radius:12px;
            padding:13px 14px; margin-bottom:10px; }}
  .line {{ display:flex; align-items:baseline; gap:8px; flex-wrap:wrap; }}
  .num {{ flex:none; display:inline-flex; align-items:center; justify-content:center;
          min-width:28px; height:22px; padding:0 7px; border-radius:6px;
          background:#ccfbf1; color:var(--docs); font-weight:800; font-size:.78rem;
          font-variant-numeric:tabular-nums; }}
  .name {{ font-weight:700; font-size:.95rem; }}
  .tag {{ flex:none; background:#ccfbf1; color:var(--docs); font-size:.68rem; font-weight:700;
          padding:2px 8px; border-radius:999px; }}
  .foot {{ display:flex; align-items:center; justify-content:space-between; gap:10px;
           margin-top:9px; flex-wrap:wrap; }}
  .dept {{ color:var(--muted); font-size:.78rem; }}
  .btns {{ display:flex; gap:6px; flex-wrap:wrap; margin-left:auto; }}
  a.btn {{ display:inline-flex; align-items:center; gap:4px; background:var(--docs); color:#fff;
           text-decoration:none; font-size:.76rem; font-weight:700; padding:7px 11px; border-radius:9px; }}
  a.btn:hover {{ filter:brightness(.92); }}
  .pgs {{ font-size:.7rem; opacity:.85; font-weight:600; }}
  .empty {{ color:var(--muted); font-size:.8rem; }}
  footer {{ margin-top:28px; padding-top:14px; border-top:1px solid var(--border);
            color:var(--muted); font-size:.8rem; }}
</style>
</head>
<body>
<div class="wrap">
  <a class="back" href="{hub}">← กลับหน้าเอกสาร</a>
  <h1>{title}</h1>
  <p class="sub">{sub} · {ok}/{total} รายการ</p>
  <ul class="list">
{rows}
  </ul>
  <footer>ลิงก์ตรง · ไฟล์มีข้อมูลผู้ป่วย/ทีมนำเสนอ ห้ามเผยแพร่ต่อสาธารณะ</footer>
</div>
</body>
</html>
"""


def pagecount(path):
    try:
        out = subprocess.run(["pdfinfo", path], capture_output=True, text=True).stdout
        for line in out.splitlines():
            if line.startswith("Pages:"):
                return line.split()[1]
    except Exception:
        pass
    return ""


def build(key):
    docs = json.load(open(DOCS, encoding="utf-8"))
    exam = [e for e in docs["exams"] if e["id"] == key][0]
    folder = os.path.join(REPO, "slides", key)
    rows = []
    for s in exam["subjects"]:
        if s.get("status") != "ok":
            continue
        name = s.get("name") or ""
        tag = SUB_SHORT.get(s.get("sub", ""), s.get("sub", ""))
        btns = []
        for d in s.get("docs", []):
            fname = os.path.basename(d["url"])
            local = os.path.join(folder, fname)
            pages = pagecount(local) if os.path.exists(local) else ""
            pgs = f'<span class="pgs">{pages} น.</span>' if pages else ""
            btns.append(f'<a class="btn" href="{fname}" target="_blank" rel="noopener">'
                        f'📄 {d["label"]} {pgs}</a>')
        dept = f'<span class="tag">{tag}</span>' if tag else '<span class="dept"></span>'
        rows.append(
            '    <li class="row">\n'
            f'      <div class="line"><span class="num">{s["num"]}</span>'
            f'<span class="name">{name}</span></div>\n'
            f'      <div class="foot">{dept}'
            f'<div class="btns">{"".join(btns)}</div></div>\n'
            '    </li>'
        )
    ok = sum(1 for s in exam["subjects"] if s.get("status") == "ok")
    total = len(exam["subjects"])
    html = TPL.format(
        title=PAGES[key]["title"], sub=PAGES[key]["sub"],
        hub=f"https://kttwatt.github.io/schedule-periopmu55/#docs/{key}",
        ok=ok, total=total, rows="\n".join(rows),
    )
    dest = os.path.join(folder, "index.html")
    open(dest, "w", encoding="utf-8").write(html)
    print("wrote", dest, ok, "/", total)


if __name__ == "__main__":
    build("cqi")
    build("case")
