#!/usr/bin/env python3
"""สร้าง docs.json (manifest เอกสารรายวิชา) จากหน้า board สไลด์ทั้ง 2 ครั้ง

แหล่งข้อมูล:
  - ~/notes/pykhr627/periop-mu55/slides/exam-18sep/index.html  (สอบครั้งที่ 1)
  - ~/notes/pykhr627/periop-mu55/slides/exam-02oct/index.html  (สอบครั้งที่ 2)
  - ~/notes/pykhr627/schedule.md                                (เอกสารเรียน/วันสอน — ถ้ามี)
ผลลัพธ์: ~/schedule-html/docs.json  (ใช้โดย build_html.py)
"""
import json, re, os, html, datetime

REPO = "/home/kttwatt/notes/pykhr627/periop-mu55"
BASE = "https://kttwatt.github.io/periop-mu55"
OUT = "/home/kttwatt/schedule-html/docs.json"

# วิชาใน blueprint OR_2 ที่อาจารย์แจ้งภายหลังว่า "ไม่ออกสอบ" → ย้ายจากกลุ่มสอบครั้งที่ 2 ไปกลุ่ม "อื่น ๆ"
# (Kit แจ้ง 1 ต.ค. 2569: ศ.นพ.อภิรักษ์ เสนอ Craniomaxillofacial · ศ.นพ.บรรพต ไม่มี Surgery in Neurology)
EXAM2_CUT = {"Craniomaxillofacial & Surgery", "Surgery in Neurology"}

BOARDS = [
    {"id": "exam1", "label": "สอบครั้งที่ 1", "date_label": "ศ. 18 ก.ย. 2569",
     "path": f"{REPO}/slides/exam-18sep/index.html", "urlbase": f"{BASE}/slides/exam-18sep/"},
    {"id": "exam2", "label": "สอบครั้งที่ 2", "date_label": "ศ. 2 ต.ค. 2569",
     "path": f"{REPO}/slides/exam-02oct/index.html", "urlbase": f"{BASE}/slides/exam-02oct/"},
]

# เอกสาร CQI / นวัตกรรมของรุ่น 55 — เรียงตามตารางนำเสนอ 12-13 พ.ย. 2569 (ห้อง 508)
# name = ชื่อภาษาอังกฤษบนหัวแถว, desc = คำอธิบายภาษาไทย (ซ่อนในการ์ดพับ), ไฟล์อยู่ที่ slides/cqi/NN-<slug>.pdf
def _cqi(sub_id, num, name, day, lecturer, docs, desc=""):
    return {"id": sub_id, "num": num, "name": name, "desc": desc, "lecturer": lecturer,
            "day": day, "qrange": "", "qcount": "", "exam": "cqi", "docs": docs,
            "status": "ok" if docs else "pending"}


def _cqi_pdf(num, slug, label="Slides"):
    fname = f"{num:02d}_{slug}_slides.pdf"
    return {"label": label, "tracking": fname, "url": f"{BASE}/slides/cqi/{fname}"}


ADDITIONAL_CQI_DOCS = [
    _cqi("cqi-group-1-uro-stone-trap", 1, "URO stone trap · กลุ่ม 1",
         "12 พ.ย. 2569", "พว.ญาณนันท์ รัตนธีรวิเชียร, พว.ชนกานต์ กำจรกิตติคุณ",
         [_cqi_pdf(1, "uro-stone-trap"),
          {"label": "รายงาน", "tracking": "01_uro-stone-trap_report.pdf",
           "url": f"{BASE}/slides/cqi/01_uro-stone-trap_report.pdf"}],
         desc="อุปกรณ์ดักเก็บเศษนิ่วจากระบบ suction (RIRS)"),
    _cqi("cqi-group-2-redose-reminder", 2, "Re-dose reminder · กลุ่ม 2",
         "12 พ.ย. 2569", "พว.เบญจมาภรณ์ ศรีแจ่ม, พว.สุนันทา ดิษฐประเสริฐ",
         [_cqi_pdf(2, "redose-reminder"),
          {"label": "รายงาน", "tracking": "02_redose-reminder_report.pdf",
           "url": f"{BASE}/slides/cqi/02_redose-reminder_report.pdf"}],
         desc="ป้ายเตือนให้ยาปฏิชีวนะซ้ำระหว่างผ่าตัด"),
    _cqi("cqi-group-3-scrub-easy", 3, "Scrub Easy · กลุ่ม 3",
         "12 พ.ย. 2569", "พว.ลักษมี ประสิทธิสุวรรณ, พว.อุชุดา เรืองวิญญูเวช",
         [_cqi_pdf(3, "scrub-easy")],
         desc="เบาะพยุงแขนและขาลดภาระการประคองอวัยวะระหว่างเตรียมผิวหนังก่อนผ่าตัด"),
    _cqi("cqi-group-4-safety-oto-packing", 4, "Safety Oto packing · กลุ่ม 4",
         "12 พ.ย. 2569", "พว.กร อังสุวรรณณเขต, ดร.สุทธินี ทองทิพย์",
         [_cqi_pdf(4, "safety-oto-packing"),
          {"label": "รายงาน", "tracking": "04_safety-oto-packing_report.pdf",
           "url": f"{BASE}/slides/cqi/04_safety-oto-packing_report.pdf"}],
         desc="สำลีซับนับครบ (ความปลอดภัยในการผ่าตัด)"),
    _cqi("cqi-group-5-iol-safety-check", 5, "IOL safety check · กลุ่ม 5",
         "12 พ.ย. 2569", "พว.กัญญาภัค ศรีสุขโภคสิน, พว.อัจฉราวดี สุบรรณเสณี",
         [_cqi_pdf(5, "iol-safety-check")],
         desc="มั่นใจทุกเลนส์ ปลอดภัยทุกดวงตา"),
    _cqi("cqi-group-6-pneumo-safe", 6, "Pneumo Safe · กลุ่ม 6",
         "12 พ.ย. 2569", "พว.สุภกฤตา ทองธานี, พว.ฐิติยา วายุภักตร์",
         [_cqi_pdf(6, "pneumo-safe"),
          {"label": "รายงาน", "tracking": "06_pneumo-safe_report.pdf",
           "url": f"{BASE}/slides/cqi/06_pneumo-safe_report.pdf"}],
         desc="สายรัดจัดระเบียบสายอุปกรณ์ IPC"),
    _cqi("cqi-group-7-hip-block", 7, "Hip B(Lock) Ultra Smooth · กลุ่ม 7",
         "13 พ.ย. 2569", "พว.อัณชลี ศรีสุข", [
             _cqi_pdf(7, "hip-block-ultra-smooth", "Slides"),
             {"label": "Link", "tracking": "cqi-hipblock-web",
              "url": "https://kttwatt.github.io/cqi-hipblock/"},
         ],
         desc="หมอนกางขาป้องกันข้อสะโพกเทียมเคลื่อนหลุด"),
    _cqi("cqi-group-8-easy-bag", 8, "Easy Bag · กลุ่ม 8",
         "13 พ.ย. 2569", "พว.วิไลวรรณ อมรเดชเทวินทร์, พว.จิระพันธุ์ รักษาชาติ",
         [_cqi_pdf(8, "easy-bag")],
         desc="ถุงรองรับกระบอกน้ำอุ่นสำหรับล้างหน้าเลนส์กล้องผ่าตัด"),
    _cqi("cqi-group-9-ipc-check-and-go", 9, "IPC Check & Go · กลุ่ม 9",
         "13 พ.ย. 2569", "พว.ธนพรรณ กุณาละสิริ",
         [_cqi_pdf(9, "ipc-check-and-go"),
          {"label": "รายงาน", "tracking": "09_ipc-check-and-go_report.pdf",
           "url": f"{BASE}/slides/cqi/09_ipc-check-and-go_report.pdf"}],
         desc="ป้องกัน DVT/PE ในผ่าตัดระบบประสาท"),
]

# Case Study — 48 ช่อง เรียงตามลำดับที่ในประกาศรายชื่อรุ่น 55 (scripts/case_roster.json)
CASE_ROSTER = {
    r["num"]: r for r in json.load(open(
        os.path.join(os.path.dirname(os.path.abspath(__file__)), "case_roster.json"),
        encoding="utf-8"))
}

CASE_DOCS = {
    1: {"topic": "Bipolar hemiarthroplasty (เปลี่ยนข้อสะโพกเทียมบางส่วน)", "sid": "6911801",
        "files": [("01_bipolar-hemiarthroplasty.pdf", "รายงาน")]},
    4: {"topic": "Cheiloplasty + rhinoplasty (ปากแหว่งเพดานโหว่)", "sid": "6911804",
        "files": [("04_cheiloplasty-rhinoplasty.pdf", "รายงาน")]},
    7: {"topic": "Modified Bentall procedure (Aortic root aneurysm)", "sid": "6911807",
        "files": [("07_modified-bentall-procedure.pdf", "รายงาน")]},
    8: {"topic": "Scissor tenotomy (กล้ามเนื้อตาทำงานผิดปกติ)", "sid": "6911808",
        "files": [("08_scissor-tenotomy.pdf", "รายงาน")]},
    10: {"topic": "URSL + Double-J stent (นิ่วท่อไต)", "sid": "6911810",
        "files": [("10_ursl-double-j-stent.pdf", "รายงาน")]},
    12: {"topic": "Planum meningioma — ผ่าตัดนำเนื้องอกเยื่อหุ้มสมอง", "sid": "6911812",
        "files": [("12_planum-meningioma.pdf", "รายงาน")]},
    13: {"topic": "Endometriosis — RSO + LSO (เยื่อบุโพรงมดลูกเจริญผิดที่)", "sid": "6911813",
        "files": [("13_endometriosis-rso-lso.pdf", "รายงาน")]},
    14: {"topic": "Partial glossectomy + MRND (มะเร็งลิ้น)", "sid": "6911814",
         "files": [("14_partial-glossectomy-mrnd.pdf", "รายงาน")]},
    22: {"topic": "Phacoemulsification (ผ่าตัดต้อกระจก)", "sid": "6911822",
        "files": [("22_phacoemulsification.pdf", "รายงาน")]},
    24: {"topic": "Suboccipital craniotomy + tumor removal (เนื้องอกสมองน้อย)", "sid": "6911824",
         "files": [("24_suboccipital-craniotomy-tumor.pdf", "รายงาน")]},
    28: {"topic": "ESS — ผ่าตัดโพรงไซนัสอักเสบเรื้อรัง", "sid": "6911828",
        "files": [("28_ess-chronic-sinusitis.pdf", "รายงาน")]},
    31: {"topic": "DORV with subaortic VSD (แก้ไขความพิการหัวใจ)", "sid": "6911831",
        "files": [("31_dorv-subaortic-vsd.pdf", "รายงาน")]},
    33: {"topic": "Arthroscopic rotator cuff repair (ซ่อมเอ็นไหล่)", "sid": "6911833",
         "files": [("33_arthroscopic-rotator-cuff-repair.pdf", "รายงาน")]},
    2: {"topic": "Orchidopexy (อัณฑะไม่ลงถุง)", "sid": "6911802",
        "files": [("02_orchidopexy.pdf", "รายงาน")]},
    3: {"topic": "Posterior spinal fusion + O-arm (osteoporotic fracture)", "sid": "6911803",
        "files": [("03_spinal-fusion-oarm_report.pdf", "รายงาน"),
                  ("03_spinal-fusion-oarm_slides.pdf", "Slides")]},
    5: {"topic": "Total thyroidectomy with NIMs (เนื้องอกต่อมไทรอยด์)", "sid": "6911805",
        "files": [("05_thyroidectomy-nims.pdf", "รายงาน")]},
    6: {"topic": "BipoLEP (ต่อมลูกหมากผ่านท่อปัสสาวะ)", "sid": "6911806",
        "files": [("06_bipolep.pdf", "รายงาน")]},
    9: {"topic": "Right NSM + SLNB + IBR", "sid": "6911809",
        "files": [("09_right-nsm-slnb-ibr.pdf", "รายงาน")]},
    11: {"topic": "Alveolar bone graft (ปากแหว่งเพดานโหว่)",
         "files": [("11_abg-cleft-bone-graft.pdf", "รายงาน")]},
    15: {"topic": "25G PPV + IOL removal + silicone oil (จอประสาทตา)", "sid": "6911815",
         "files": [("15_ppv25g-vitrectomy.pdf", "รายงาน")]},
    16: {"topic": "TLH + BS + left ovarian cystectomy + adhesiolysis", "sid": "6911816",
         "files": [("16_tlh-bs-cystectomy-adhesiolysis.pdf", "รายงาน")]},
    17: {"topic": "Open segment 8 segmentectomy (ผ่าตัดตับบางส่วน)", "sid": "6911817",
         "files": [("17_segment-8-segmentectomy.pdf", "รายงาน")]},
    18: {"topic": "RIRS (ส่องกล้องสลายนิ่วในไตผ่านท่อไต)", "sid": "6911818",
         "files": [("18_rirs-kidney-stone.pdf", "รายงาน")]},
    19: {"topic": "Superficial parotidectomy with NIMS (เนื้องอกต่อมน้ำลาย)", "sid": "6911819",
         "files": [("19_parotidectomy-nims.pdf", "รายงาน")]},
    20: {"topic": "TUR-P (ตัดต่อมลูกหมากผ่านท่อปัสสาวะ)", "sid": "6911820",
         "files": [("20_turp.pdf", "รายงาน")]},
    21: {"topic": "Acute Type A aortic dissection — Hemiarch replacement", "sid": "6911821",
         "files": [("21_hemiarch-type-a-dissection.pdf", "รายงาน")]},
    23: {"topic": "STA-MCA bypass with EDAMs (Moya moya disease)", "sid": "6911823",
         "files": [("23_sta-mca-bypass.pdf", "รายงาน")]},
    25: {"topic": "Laminectomy L3-S1 + PSF under O-arm (Spinal canal stenosis)", "sid": "6911825",
         "files": [("25_laminectomy-l3s1.pdf", "รายงาน")]},
    26: {"topic": "Total mastectomy + SLNB", "sid": "6911826",
         "files": [("26_mastectomy-slnb.pdf", "รายงาน")]},
    27: {"topic": "Insulinoma — ผ่าตัดตับอ่อนแบบ robot-assisted",
         "files": [("27_insulinoma.pdf", "รายงาน")]},
    29: {"topic": "Tympanoplasty (ปะเยื่อแก้วหู)", "sid": "6911829",
         "files": [("29_tympanoplasty.pdf", "รายงาน")]},
    30: {"topic": "CLTI — bypass + angioplasty ขาซ้าย", "sid": "6911830",
         "files": [("30_clti-bypass-angioplasty.pdf", "รายงาน")]},
    35: {"topic": "Laparoscopic LAR + colostomy", "sid": "6911835",
         "files": [("35_lap-lar-colostomy.pdf", "รายงาน")]},
    36: {"topic": "Bilateral total knee arthroplasty", "sid": "6911836",
         "files": [("36_btka-bilateral-knee.pdf", "รายงาน")]},
    37: {"topic": "Penetrating keratoplasty (เปลี่ยนกระจกตาทั้งชั้น)", "sid": "6911837",
         "files": [("37_pkp-corneal-transplant.pdf", "รายงาน")]},
    38: {"topic": "Total abdominal hysterectomy + BSO (มะเร็งรังไข่)", "sid": "6911838",
         "files": [("38_tah-bso.pdf", "รายงาน")]},
    39: {"topic": "EVAR — ซ่อมหลอดเลือดแดงใหญ่ช่องท้องโป่งพองผ่านสายสวน", "sid": "6911839",
         "files": [("39_evar-aaa-repair.pdf", "รายงาน")]},
    40: {"topic": "Redo CABG — ผ่าตัดบายพาสหลอดเลือดหัวใจซ้ำ", "sid": "6911840",
         "files": [("40_redo-cabg.pdf", "รายงาน")]},
    41: {"topic": "Robotic-assisted gastrectomy (ตัดกระเพาะบางส่วนด้วยหุ่นยนต์)", "sid": "6911841",
         "files": [("41_robotic-gastrectomy.pdf", "รายงาน")]},
    43: {"topic": "Laparoscopic TEP hernioplasty (ไส้เลื่อนขาหนีบ)", "sid": "6911843",
         "files": [("43_lap-tep-hernioplasty.pdf", "รายงาน")]},
    42: {"topic": "Scoliosis spinal fusion + O-arm", "sid": "6911842",
         "files": [("42_scoliosis-fusion-oarm.pdf", "รายงาน")]},
    44: {"topic": "CRIF with cephalomedullary nail (กระดูกต้นขาหัก)", "sid": "6911844",
         "files": [("44_crif-cephalomedullary-nail.pdf", "รายงาน")]},
    45: {"topic": "Laparoscopic bilateral ovarian cystectomy", "sid": "6911845",
         "files": [("45_lap-bilateral-ovarian-cystectomy.pdf", "รายงาน")]},
    46: {"topic": "TAH + BS — Deep infiltrating endometriosis", "sid": "6911846",
         "files": [("46_tah-die-endometriosis.pdf", "รายงาน")]},
    48: {"topic": "VATS lobectomy + lymph node dissection", "sid": "6911848",
         "files": [("48_vats-lobectomy.pdf", "รายงาน")]},
}

ADDITIONAL_CASE_DOCS = [
    {
        "id": f"case-{i:02d}",
        "num": i,
        "name": CASE_DOCS[i]["topic"] if i in CASE_DOCS else "",
        "sub": CASE_ROSTER[i]["sub"] if i in CASE_ROSTER else "",
        "desc": "",
        "lecturer": "",
        "day": "", "qrange": "", "qcount": "", "exam": "case",
        "docs": [{"label": lbl, "tracking": fn, "url": f"{BASE}/slides/case/{fn}"}
                 for fn, lbl in CASE_DOCS[i]["files"]] if i in CASE_DOCS else [],
        "status": "ok" if i in CASE_DOCS else "pending",
    }
    for i in range(1, 49)
]

# Scheduled lecturer handouts that are not part of either exam board. Keep them
# discoverable in the schedule site's "อื่น ๆ" documents group without changing exam scope.
ADDITIONAL_OTHER_DOCS = [{
    "id": "quality-improvement-project",
    "num": 52,
    "name": "การจัดทำโครงการพัฒนาคุณภาพ",
    "lecturer": "ดร.วรรณวิมล คงสุวรรณ",
    "day": "5 ต.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "Handout",
        "url": f"{BASE}/slides/other/2026-10-05-quality-improvement-project-handout.pdf",
    }],
    "status": "ok",
}, {
    "id": "non-technical-skills-patient-safety",
    "num": None,
    "name": "Non-technical Skills for Patient Safety",
    "lecturer": "ดร.วรรณวิมล คงสุวรรณ",
    "day": "2 ต.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "เอกสาร",
        "url": f"{BASE}/slides/exam-02oct/2026-10-02-non-technical-skills-patient-safety.pdf",
    }],
    "status": "ok",
}, {
    "id": "acute-limb-ischemia",
    "num": 55,
    "name": "Evolution of Treatment in Acute Limb Ischemia",
    "lecturer": "พว.อาณดา แก้วนาคุณมณี",
    "day": "30 พ.ย.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-11-30-acute-limb-ischemia.pdf",
    }],
    "status": "ok",
}, {
    "id": "corneal-transplant-nursing",
    "num": 56,
    "name": "บทบาทพยาบาลห้องผ่าตัดกับการผ่าตัดเปลี่ยนกระจกตา",
    "lecturer": "พว.อัจฉราวดี สุบรรณเสณี",
    "day": "1 ธ.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-12-01-corneal-transplant-nursing.pdf",
    }],
    "status": "ok",
}, {
    "id": "lymphedema-surgery-nursing",
    "num": 57,
    "name": "บทบาทการพยาบาลในการผ่าตัด Lymphedema",
    "lecturer": "พว.พีรดา คุณานันทกิจ",
    "day": "1 ธ.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-12-01-lymphedema.pdf",
    }],
    "status": "ok",
}, {
    "id": "full-endoscopic-discectomy",
    "num": 58,
    "name": "บทบาทพยาบาลในการดูแลผู้ป่วยผ่าตัด Full Endoscopic Discectomy",
    "lecturer": "พว.กฤษณี ก้อนพิงค์",
    "day": "2 ธ.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-12-02-full-endoscopic-discectomy.pdf",
    }],
    "status": "ok",
}, {
    "id": "gi-endoscopy-new-technology",
    "num": 59,
    "name": "New Technology in GI Scope: What Endoscopy Nurses Should Know?",
    "lecturer": "พว.ภัคภร เกตุสีสังข์",
    "day": "2 ธ.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-12-02-gi-endoscopy-new-technology.pdf",
    }],
    "status": "ok",
}, {
    "id": "ca-endometrium-nursing",
    "num": 60,
    "name": "บทบาทการพยาบาลผู้ป่วย CA Endometrium",
    "lecturer": "พว.ธิติยา ศาลไพล",
    "day": "2 ธ.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-12-02-ca-endometrium.pdf",
    }],
    "status": "ok",
}, {
    "id": "clinical-practice-orientation",
    "num": 53,
    "name": "Orientation การฝึกภาคปฏิบัติ",
    "lecturer": "พว.วริศรา ตุวยานนท์",
    "day": "9 ต.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-10-09-clinical-practice-orientation.pdf",
    }],
    "status": "ok",
}, {
    "id": "periop-nursing-management",
    "num": 54,
    "name": "หลักการบริหารและจัดการงานการพยาบาล",
    "lecturer": "ดร.วรรณวิมล คงสุวรรณ",
    "day": "9 ต.ค.",
    "qrange": "",
    "qcount": "",
    "exam": "other",
    "docs": [{
        "label": "สไลด์",
        "url": f"{BASE}/slides/other/2026-10-09-periop-nursing-management.pdf",
    }],
    "status": "ok",
}]

ADDITIONAL_SEMINAR_DOCS = [{
    "id": "seminar-group-3-msd-prevention",
    "num": 3,
    "name": "จากอาการปวดสู่การป้องกัน: การจัดการ MSDs อย่างเป็นระบบ · กลุ่ม 3",
    "lecturer": "",
    "day": "7 ต.ค. 2569",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "Slides",
        "tracking": "2026-10-07_group-3_msd-prevention-system.pdf",
        "url": f"{BASE}/slides/seminar/2026-10-07_group-3_msd-prevention-system.pdf",
    }, {
        "label": "เพิ่มเติม",
        "tracking": "group-3_anti-fatigue-floor-mat-study.pdf",
        "url": f"{BASE}/slides/seminar/group-3_anti-fatigue-floor-mat-study.pdf",
    }, {
        "label": "รายงาน",
        "tracking": "group-3_msd-prevention-report.pdf",
        "url": f"{BASE}/slides/seminar/group-3_msd-prevention-report.pdf",
    }],
    "status": "ok",
}, {
    "id": "seminar-group-4-c-arm-radiation-safety",
    "num": 4,
    "name": "C-Arm Radiation Safety · กลุ่ม 4",
    "lecturer": "",
    "day": "7 ต.ค. 2569",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "Slides",
        "tracking": "2026-10-07_group-4_c-arm-radiation-safety.pdf",
        "url": f"{BASE}/slides/seminar/2026-10-07_group-4_c-arm-radiation-safety.pdf",
    }, {
        "label": "Simulator",
        "tracking": "carm-simulator",
        "url": "https://kttwatt.github.io/carm-simulator/",
    }],
    "status": "ok",
}, {
    "id": "seminar-group-5-sharps-safety",
    "num": 5,
    "name": "Sharps Safety · กลุ่ม 5",
    "lecturer": "",
    "day": "",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "Slides",
        "tracking": "group-5_sharps-safety.pdf",
        "url": f"{BASE}/slides/seminar/group-5_sharps-safety.pdf",
    }],
    "status": "ok",
}, {
    "id": "seminar-group-6-supervision-new-graduate-or-nurses",
    "num": 6,
    "name": "รูปแบบการนิเทศงานพยาบาลจบใหม่ในห้องผ่าตัด · กลุ่ม 6",
    "lecturer": "",
    "day": "8 ต.ค. 2569",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "Slides",
        "tracking": "2026-10-08_group-6_supervision-new-graduate-OR-nurses.pdf",
        "url": f"{BASE}/slides/seminar/2026-10-08_group-6_supervision-new-graduate-OR-nurses.pdf",
    }, {
        "label": "เพิ่มเติม",
        "tracking": "group-6_aorn-images.pdf",
        "url": f"{BASE}/slides/seminar/group-6_aorn-images.pdf",
    }, {
        "label": "รายงาน",
        "tracking": "group-6_supervision-report.pdf",
        "url": f"{BASE}/slides/seminar/group-6_supervision-report.pdf",
    }],
    "status": "ok",
}, {
    "id": "seminar-group-7-surgical-smoke-safety",
    "num": 7,
    "name": "Surgical Smoke Safety Protocols · กลุ่ม 7",
    "lecturer": "",
    "day": "",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "Slides",
        "tracking": "group-7_surgical-smoke-safety-protocols.pdf",
        "url": f"{BASE}/slides/seminar/group-7_surgical-smoke-safety-protocols.pdf",
    }, {
        "label": "รายงาน",
        "tracking": "2026-10-08_surgical-smoke-safety-report.pdf",
        "url": f"{BASE}/slides/seminar/2026-10-08_surgical-smoke-safety-report.pdf",
    }],
    "status": "ok",
}, {
    "id": "seminar-group-8-rsi",
    "num": 8,
    "name": "RSI · กลุ่ม 8",
    "lecturer": "",
    "day": "",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "Slides",
        "tracking": "group-8_rsi.pdf",
        "url": f"{BASE}/slides/seminar/group-8_rsi.pdf",
    }],
    "status": "ok",
}, {
    "id": "seminar-patient-positioning",
    "num": None,
    "name": "การจัดท่าผู้ป่วยในการผ่าตัดอย่างปลอดภัย · ไม่ระบุกลุ่ม",
    "lecturer": "ศ.ดร.อุษาวดี อัศดรวิเศษ, ผศ.ดร.รัตติมา ศิริโหราชัย",
    "day": "",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "รายงาน",
        "tracking": "patient-positioning-safety-report.pdf",
        "url": f"{BASE}/slides/seminar/patient-positioning-safety-report.pdf",
    }],
    "status": "ok",
}, {
    "id": "seminar-single-use-device-reuse",
    "num": None,
    "name": "Safe Management of Reuse Single-use Medical Devices · ไม่ระบุกลุ่ม",
    "lecturer": "ศ.ดร.อุษาวดี อัศดรวิเศษ, อ.นลินทิพย์ นิรันดร์ทวีชัย, พว.นัทฐา โพธิโยธิน",
    "day": "",
    "qrange": "",
    "qcount": "",
    "exam": "seminar",
    "docs": [{
        "label": "รายงาน",
        "tracking": "single-use-device-reuse-safety-report.pdf",
        "url": f"{BASE}/slides/seminar/single-use-device-reuse-safety-report.pdf",
    }],
    "status": "ok",
}]



def slug(text, prefix):
    s = re.sub(r'[^a-z0-9]+', '-', text.lower()).strip('-')
    if not s:                     # ชื่อไทยล้วน → ใช้ prefix + เลขลำดับ
        s = prefix
    return s[:48]


def parse_board(path, urlbase, exam_id):
    h = open(path, encoding="utf-8").read()
    # เดินตามเอกสาร: day-header แล้วตามด้วยชุด <li class="row ...">
    tokens = []
    for m in re.finditer(r'<div class="day-header">(.*?)</div>|<li class="row([^"]*)">(.*?)</li>', h, re.S):
        if m.group(1) is not None:
            day = re.sub(r'<[^>]+>', '', m.group(1)).strip()
            tokens.append(("day", day))
        else:
            tokens.append(("row", (m.group(2), m.group(3))))

    subjects, cur_day = [], ""
    for kind, val in tokens:
        if kind == "day":
            cur_day = val
            continue
        cls, block = val
        num = re.search(r'<span class="num">(\d+)</span>', block)
        subj = re.search(r'<span class="subject">(.*?)</span>', block, re.S)
        lect = re.search(r'<span class="lecturer">(.*?)</span>', block, re.S)
        qr = re.search(r'<span class="qrange">(.*?)</span>', block, re.S)
        qc = re.search(r'<span class="qcount">(.*?)</span>', block, re.S)
        docs = re.findall(r'href="([^"#?]+\.pdf)"', block)
        name = html.unescape(re.sub(r'<[^>]+>', '', subj.group(1))).strip() if subj else ""
        lecturer = html.unescape(re.sub(r'<[^>]+>', '', lect.group(1))).strip() if lect else ""
        # ตัดข้อความ qrange ที่ติดมากับ lecturer ออก (เผื่อ parser อื่นแทรก)
        if qr:
            lecturer = lecturer.replace(html.unescape(re.sub(r'<[^>]+>', '', qr.group(1))), "").strip()
        sid = slug(name, f"{exam_id}-{num.group(1) if num else 'x'}")
        item = {
            "id": sid,
            "num": int(num.group(1)) if num else None,
            "name": name,
            "lecturer": lecturer,
            "day": cur_day,
            "qrange": html.unescape(re.sub(r'<[^>]+>', '', qr.group(1))).strip() if qr else "",
            "qcount": html.unescape(re.sub(r'<[^>]+>', '', qc.group(1))).strip() if qc else "",
            "exam": exam_id,
            "docs": [{"label": "เอกสาร", "url": urlbase + filename} for filename in docs],
            "status": "ok" if docs else "pending",
        }
        subjects.append(item)
    return subjects


def main():
    out = {"generated": datetime.date.today().isoformat(), "exams": []}
    for b in BOARDS:
        subs = parse_board(b["path"], b["urlbase"], b["id"])
        # ครั้งที่ 1: ตัด Thoracic ที่เลื่อนไปสอบครั้งที่ 2 (ปรากฏใน board ครั้งที่ 1 ด้วย)
        if b["id"] == "exam1":
            subs = [s for s in subs if "thoracic" not in s["name"].lower()]
            out["exams"].append({
                "id": b["id"], "label": b["label"], "date_label": b["date_label"],
                "urlbase": b["urlbase"], "subjects": subs,
            })
            continue

        # ขอบเขตสอบครั้งที่ 2 ยึด PDF OR_2 ที่ Kit ส่ง (25 วิชา / 134 ข้อ)
        # ห้ามอาศัยช่วงเลขแถวของ board: MEWS (#25) ไม่มีใน blueprint
        with open("exam2-blueprint.json", encoding="utf-8") as f:
            blueprint = json.load(f)
        by_num = {s["num"]: s for s in subs}
        official = []
        for row in blueprint["subjects"]:
            s = by_num.get(row["board_num"])
            if s is None or s["name"] != row["subject"]:
                raise ValueError(f'Blueprint/board mismatch: {row}')
            s["qcount"] = f'{row["questions"]} ข้อ'
            official.append(s)
        if len(official) != len(blueprint["subjects"]) or sum(
            int(s["qcount"].split()[0]) for s in official
        ) != blueprint["total_questions"]:
            raise ValueError("Blueprint totals mismatch")
        # อาจารย์แจ้งภายหลังว่าไม่ออกสอบ → ย้ายออกจากกลุ่มสอบครั้งที่ 2 (ไปอยู่ "อื่น ๆ" ไม่ลบเอกสาร)
        cut = [s for s in official if s["name"] in EXAM2_CUT]
        if {s["name"] for s in cut} != EXAM2_CUT:
            raise ValueError(f'EXAM2_CUT not found on the board: {EXAM2_CUT - {s["name"] for s in cut}}')
        official = [s for s in official if s["name"] not in EXAM2_CUT]
        exam2_questions = sum(int(s["qcount"].split()[0]) for s in official)
        official_nums = {s["num"] for s in official}
        other = [s for s in subs if s["num"] not in official_nums]
        for s in other:
            s["exam"] = "other"
        other.extend(ADDITIONAL_OTHER_DOCS)
        out["exams"].append({
            "id": "exam2", "label": "สอบครั้งที่ 2",
            "date_label": f'ศ. 2 ต.ค. 2569 · {len(official)} วิชา / {exam2_questions} ข้อ'
                          + (f' (ตัด {len(cut)} วิชาที่อาจารย์แจ้งว่าไม่ออกสอบ)' if cut else ''),
            "urlbase": b["urlbase"], "subjects": official,
        })
        out["exams"].append({
            "id": "other", "label": "อื่น ๆ", "date_label": "ยังไม่อยู่ในลิสต์ทางการ — เก็บไว้ดู",
            "urlbase": b["urlbase"], "subjects": other,
        })
    out["exams"].append({
        "id": "seminar", "label": "สัมมนา", "date_label": "รวมเอกสารสัมมนา",
        "urlbase": "https://kttwatt.github.io/carm-live/", "subjects": ADDITIONAL_SEMINAR_DOCS,
    })
    out["exams"].append({
        "id": "cqi", "label": "CQI", "date_label": "รุ่น 55 · ตามตารางนำเสนอ 12–13 พ.ย. 2569",
        "urlbase": f"{BASE}/slides/cqi/", "subjects": ADDITIONAL_CQI_DOCS,
    })
    out["exams"].append({
        "id": "case", "label": "Case Study",
        "date_label": f'เรียงตามเลขที่ 1–48 · มีเอกสาร {sum(1 for s in ADDITIONAL_CASE_DOCS if s["status"] == "ok")} ราย',
        "urlbase": f"{BASE}/slides/case/", "subjects": ADDITIONAL_CASE_DOCS,
    })
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(out, f, ensure_ascii=False, indent=2)

    for e in out["exams"]:
        ok = sum(1 for s in e["subjects"] if s["status"] == "ok")
        unit = "รายการ" if e["id"] in ("seminar", "cqi", "case") else "วิชา"
        print(f'{e["label"]}: {len(e["subjects"])} {unit} · มีเอกสาร {ok} · รอเอกสาร {len(e["subjects"])-ok}')
        for s in e["subjects"][:3]:
            print(f'   - [{s["num"]}] {s["name"]} | {s["lecturer"]} | {s["day"]} | {s["qrange"]} | {len(s["docs"])} doc')
    print("wrote", OUT, os.path.getsize(OUT), "bytes")
    # ตรวจ: เอกสารทุกไฟล์ใน manifest ต้องมีอยู่จริงในเครื่อง
    missing = []
    for e in out["exams"]:
        for s in e["subjects"]:
            for d in s["docs"]:
                if d["url"].startswith(BASE + "/"):
                    local = d["url"].replace(BASE + "/", REPO + "/", 1)
                    if not os.path.exists(local):
                        missing.append(local)
    print("ไฟล์เอกสารที่หาไม่เจอ:", missing if missing else "ไม่มี (ครบทุกไฟล์)")


if __name__ == "__main__":
    main()
