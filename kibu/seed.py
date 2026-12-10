"""Fictional demo data, inserted automatically the first time the app starts
(only when the users table is empty).

All companies, people and jobs are invented for the university demo.
DEMO_PASSWORD is a throw-away value for local demonstration accounts only.
Change it or delete the demo accounts before showing the app to anyone
outside the classroom.
"""

from werkzeug.security import generate_password_hash

from .db import get_db, now_str

DEMO_PASSWORD = "KibuDemo2026"
DEMO_SEEKER_EMAIL = "aday@kibu.test"

EMPLOYERS = [
    # email, company, location, description
    ("mavikiyi@kibu.test", "Mavi Kıyı Otel", "Girne",
     "Girne sahilinde 120 odalı butik otel. Misafir memnuniyetini her şeyin önünde tutuyoruz."),
    ("adatek@kibu.test", "AdaTek Çözümler", "Lefkoşa",
     "Kıbrıs'taki KOBİ'lere BT destek ve yazılım hizmetleri sunan teknoloji şirketi."),
    ("portakal@kibu.test", "Portakal Kahve", "Gazimağusa",
     "Üniversite bölgesinde samimi bir kahve dükkânı."),
    ("kuzeynokta@kibu.test", "Kuzey Nokta", "Lefkoşa",
     "Elektronik ve yaşam ürünleri satan perakende mağazası."),
]

# employer index, title, location, type, salary, tags, description
JOBS = [
    (0, "Misafir İlişkileri Görevlisi", "Girne", "full_time", "₺28.000 – ₺35.000",
     "Turizm, İngilizce, İletişim",
     "Misafirlerimizi karşılayacak, rezervasyon süreçlerine destek olacak ve güler yüzlü iletişim "
     "kuracak ekip arkadaşı arıyoruz. İngilizce bilgisi tercih sebebidir."),
    (1, "Junior IT Support", "Lefkoşa", "part_time", "Mülakatta",
     "Teknoloji, Öğrenci dostu, Destek",
     "Donanım kurulumuna ve günlük teknik destek işlerine yardımcı olabilecek, öğrenmeye açık "
     "ekip arkadaşı arıyoruz."),
    (2, "Barista", "Gazimağusa", "part_time", "Saatlik ücret",
     "Kafe, Esnek saatler",
     "Ekibimize güler yüzlü barista arıyoruz. Önceki deneyim zorunlu değildir; eğitim veriyoruz."),
    (1, "Sosyal Medya Asistanı", "Girne", "internship", "Ücretli staj",
     "Tasarım, Pazarlama, Staj",
     "İçerik üretmeyi seven, sosyal medya trendlerini takip eden yaratıcı bir stajyer arıyoruz."),
    (0, "Ön Büro Asistanı", "Girne", "part_time", "Mülakatta",
     "Otel, Öğrenci dostu",
     "Ön büro ekibimize haftanın belirli günlerinde destek olacak sorumluluk sahibi çalışma arkadaşı."),
    (3, "Satış Danışmanı", "Lefkoşa", "full_time", "Mülakatta",
     "Satış, Müşteri ilişkileri",
     "Mağazamızda ürün danışmanlığı ve müşteri iletişimi süreçlerinde görev alacak çalışma arkadaşı."),
]


def seed_demo_data():
    conn = get_db()
    ts = now_str()
    pw = generate_password_hash(DEMO_PASSWORD)

    employer_ids = []
    for email, company, location, description in EMPLOYERS:
        cur = conn.execute(
            "INSERT INTO users (email, password_hash, role, created_at) VALUES (?, ?, 'employer', ?)",
            (email, pw, ts))
        employer_ids.append(cur.lastrowid)
        conn.execute(
            "INSERT INTO employer_profiles (user_id, company_name, location, description) VALUES (?, ?, ?, ?)",
            (cur.lastrowid, company, location, description))

    cur = conn.execute(
        "INSERT INTO users (email, password_hash, role, created_at) VALUES (?, ?, 'seeker', ?)",
        (DEMO_SEEKER_EMAIL, pw, ts))
    conn.execute(
        "INSERT INTO seeker_profiles (user_id, full_name, location, skills, bio) VALUES (?, ?, ?, ?, ?)",
        (cur.lastrowid, "Demo Aday", "Lefkoşa", "İngilizce, Müşteri ilişkileri, MS Office",
         "Yakın Doğu Üniversitesi öğrencisiyim; yarı zamanlı ve tam zamanlı fırsatlara açığım."))

    for emp_index, title, location, emp_type, salary, tags, description in JOBS:
        company = EMPLOYERS[emp_index][1]
        conn.execute(
            """INSERT INTO jobs (employer_id, title, company_name, location, employment_type,
                                 salary, description, tags, created_at)
               VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)""",
            (employer_ids[emp_index], title, company, location, emp_type, salary, description, tags, ts))
    conn.commit()
