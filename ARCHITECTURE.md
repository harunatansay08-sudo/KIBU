# KİBU — Mimari Doküman

## 1. Genel bakış

KİBU klasik bir **sunucu tarafında render edilen (server-side rendered)** web uygulamasıdır:

```
 Tarayıcı                         Flask (Python)                          SQLite
┌───────────────┐  HTTP GET/POST ┌──────────────────────────────────┐  SQL   ┌──────────────┐
│ HTML + CSS    │ ─────────────▶ │ before_request:                  │ ─────▶ │ kibu.sqlite3 │
│ main.js       │                │   load_logged_in_user, csrf      │        │ 8 tablo      │
│ (toast, modal,│                │ route fonksiyonu (blueprint)     │ ◀───── │              │
│  doğrulama)   │ ◀───────────── │   doğrula → yetki → sorgu        │  rows  └──────────────┘
└───────────────┘  HTML / 302    │ render_template (Jinja2)         │
                                 └──────────────────────────────────┘
```

- Tarayıcı bir sayfa ister (**GET**) veya form gönderir (**POST**).
- Flask önce kullanıcıyı oturumdan yükler ve POST'larda CSRF token'ını kontrol eder.
- İlgili **route** fonksiyonu girdiyi doğrular, yetkiyi kontrol eder, SQL çalıştırır.
- Sonuç ya bir **HTML sayfası** (Jinja2 şablonu) ya da başka sayfaya **yönlendirme (302)** olur.
- JSON API veya tek sayfa uygulaması (SPA) yoktur. JavaScript yalnızca kullanıcı deneyimini iyileştirir.

**Post/Redirect/Get deseni:** Başarılı her POST'tan sonra sayfa bir GET adresine yönlendirilir. Böylece kullanıcı F5'e bastığında form ikinci kez gönderilmez (ör. aynı mesaj iki kez kaydedilmez).

## 2. Bileşenler

| Dosya | Görev |
|---|---|
| `app.py` | `create_app()`'i çağırır; `flask run` veya `python app.py` bu dosyayı kullanır |
| `kibu/__init__.py` | **Application factory**: ayarlar, gizli anahtar, veritabanı kurulumu, hook'lar, blueprint kaydı, hata sayfaları |
| `kibu/db.py` | İstek başına tek SQLite bağlantısı (`g.db`), `query_one/query_all/execute` yardımcıları, `init-db`/`seed-db` komutları, Türkçe küçük harf fonksiyonu |
| `kibu/security.py` | `login_required`, `role_required`, CSRF üretme/doğrulama, güvenli `next` kontrolü, güvenlik başlıkları |
| `kibu/validators.py` | Her form için sunucu tarafı doğrulama (`data, errors` döner) |
| `kibu/services.py` | Birden çok route'un kullandığı sorgular; **`get_application_for_user`** nesne seviyesi yetki kontrolü |
| `kibu/templating.py` | Jinja filtreleri (tarih, baş harf, durum etiketi) ve rol bazlı menü |
| `kibu/constants.py` | Şehir, çalışma şekli, başvuru durumu, mülakat türü listeleri |
| `kibu/routes/*.py` | Blueprint'ler (aşağıdaki tablo) |
| `templates/` | `base.html` (kabuk) + her sayfa için bir şablon + `_macros.html` (tekrar kullanılabilir parçalar) |
| `static/` | `style.css` (prototipten), `main.js` |

## 3. Flask route'ları

| Blueprint | Metot | URL | Kim | Açıklama |
|---|---|---|---|---|
| auth | GET/POST | `/register` | Herkes | Kayıt (aday/işveren) |
| auth | GET/POST | `/login` | Herkes | Giriş |
| auth | POST | `/logout` | Giriş yapmış | Çıkış |
| main | GET | `/` | Herkes | Ana sayfa (hero, istatistik, öne çıkan ilanlar) |
| main | GET | `/about` | Herkes | Nasıl çalışır |
| main | GET | `/jobs?q=&location=&type=&page=` | Herkes | Arama + filtre + sayfalama (10 ilan/sayfa) |
| main | GET | `/companies/<employer_id>` | Herkes | Herkese açık şirket sayfası + açık ilanları |
| main | GET | `/jobs/<id>` | Herkes | İlan detayı (yayında değilse yalnızca sahibi) |
| main | GET | `/dashboard` | Giriş yapmış | Role göre panele yönlendirir |
| main | GET | `/notifications` | Giriş yapmış | Bildirimler (açılınca okundu olur) |
| seeker | GET | `/seeker/dashboard` | Aday | Aday paneli |
| seeker | POST | `/seeker/jobs/<id>/apply` | Aday | Başvuru |
| employer | GET | `/employer/dashboard` | İşveren | İşveren paneli |
| employer | GET | `/employer/jobs` | İşveren | Kendi ilanları |
| employer | GET/POST | `/employer/jobs/new` | İşveren | İlan oluştur |
| employer | GET/POST | `/employer/jobs/<id>/edit` | İlan sahibi | İlan düzenle |
| employer | POST | `/employer/jobs/<id>/toggle` | İlan sahibi | Yayına al / kaldır |
| applications | GET | `/applications` | Giriş yapmış | Aday: kendi başvuruları · İşveren: ilanlarına gelenler (filtreli) |
| applications | GET | `/applications/<id>` | Başvurunun iki tarafı | Başvuru detayı, zaman çizelgesi, mülakatlar |
| applications | POST | `/applications/<id>/status` | İlan sahibi | Durum güncelle |
| applications | POST | `/applications/<id>/interviews` | İlan sahibi | Mülakat planla |
| applications | POST | `/interviews/<id>/cancel` | İlan sahibi | Mülakat iptal |
| applications | POST | `/applications/<id>/withdraw` | Başvuran aday | Başvuruyu geri çek (açık mülakatlar iptal olur) |
| applications | POST | `/interviews/<id>/respond` | Başvuran aday | Mülakatı onayla / uygun değilim |
| applications | GET | `/interviews` | Giriş yapmış | Yaklaşan / geçmiş mülakatlar |
| messages | GET | `/messages?app=<id>` | Giriş yapmış (katılımcı) | Konuşma listesi + seçili sohbet |
| messages | POST | `/applications/<id>/messages` | Başvurunun iki tarafı | Mesaj gönder |
| profile | GET/POST | `/profile` | Giriş yapmış | Profil düzenle |
| profile | POST | `/profile/password` | Giriş yapmış | Şifre değiştir (mevcut şifre doğrulanır) |
| profile | POST | `/profile/cv`, `/profile/cv/delete` | Aday | CV yükle / sil |
| profile | GET | `/cv/<user_id>` | Sahibi veya başvuru almış işveren | CV indir |

## 4. Veritabanı ilişkileri

```
users (1) ──── (1) seeker_profiles          users.role = 'seeker'
users (1) ──── (1) employer_profiles        users.role = 'employer'
users (1) ──── (N) jobs                     jobs.employer_id
jobs  (1) ──── (N) applications             applications.job_id
users (1) ──── (N) applications             applications.applicant_id   UNIQUE(job_id, applicant_id)
applications (1) ── (N) messages            messages.application_id (+ sender_id, recipient_id → users)
applications (1) ── (N) interviews          interviews.application_id
users (1) ──── (N) notifications            notifications.user_id
```

| Tablo | Amaç | Önemli kısıtlar |
|---|---|---|
| `users` | Giriş bilgisi ve rol | `email UNIQUE COLLATE NOCASE`, `role CHECK IN ('seeker','employer')`, yalnızca `password_hash` |
| `seeker_profiles` | Ad, şehir, yetenek, hakkında, telefon, CV | PK = FK (`user_id`) → 1-1 ilişki |
| `employer_profiles` | Şirket adı, şehir, açıklama, iletişim | PK = FK (`user_id`) |
| `jobs` | İlanlar | `employment_type CHECK`, `is_active` 0/1 |
| `applications` | İlan ↔ aday bağlantısı, durum, not | `status CHECK` (6 durum, `withdrawn` yalnızca aday tarafından), **`UNIQUE(job_id, applicant_id)`** |
| `messages` | Başvuruya bağlı mesajlar | `length(body) BETWEEN 1 AND 2000`, `is_read` |
| `interviews` | Mülakat önerileri | `mode CHECK`, `status` scheduled/cancelled, `applicant_response` pending/accepted/declined |
| `notifications` | Site içi bildirimler | `user_id`, `is_read` |

- **`applications` tablosu sistemin merkezidir**: mesajlar ve mülakatlar her zaman bir başvuruya bağlıdır. Böylece "bu sohbeti kim görebilir?" sorusunun cevabı tek yerden çıkar: başvuruyu yapan aday ve ilanın sahibi işveren.
- Tüm yabancı anahtarlar `ON DELETE CASCADE` kullanır ve `PRAGMA foreign_keys = ON` her bağlantıda açılır.
- İndeksler sık kullanılan sorgular için eklendi: işverenin ilanları, adayın başvuruları, bir başvurunun mesajları, okunmamış mesaj sayısı.

## 5. Kimlik doğrulama ve yetkilendirme

**Kimlik doğrulama (authentication)**

1. Kayıt: `generate_password_hash(password)` → `users.password_hash` (scrypt + rastgele salt). Düz metin şifre hiçbir yerde saklanmaz.
2. Giriş: `check_password_hash(hash, password)`. Hatalı e-posta ve hatalı şifre için **aynı mesaj** gösterilir (hangi e-postaların kayıtlı olduğu sızdırılmaz).
3. Başarılı girişte `session.clear()` + `session["user_id"] = id`. Flask oturumu, `SECRET_KEY` ile **imzalanmış** bir çerezdir; kullanıcı içeriğini değiştiremez.
4. Her istekte `load_logged_in_user` çalışır ve `g.user`'ı doldurur.
5. Çıkış yalnızca **POST** ile yapılır (başka bir sitenin `<img src="/logout">` ile sizi çıkarmasını engeller).

**Yetkilendirme (authorization) — üç katman**

| Katman | Soru | Kod |
|---|---|---|
| 1. Giriş | Giriş yapılmış mı? | `@login_required` → yoksa `/login?next=...` |
| 2. Rol | Bu sayfa bu rol için mi? | `@role_required("employer")` → değilse **403** |
| 3. Nesne | Bu kayıt bu kullanıcıya mı ait? | `get_own_job()`, `get_application_for_user()` → değilse **403**, yoksa **404** |

Örnek: Rakip bir işveren `/applications/5/status` adresine POST gönderirse rol kontrolünü geçer (o da işveren), ama `get_application_for_user` başvurunun `employer_id`'sinin kendisi olmadığını görür ve 403 döner. Bu durum `test_other_employer_cannot_view_or_change_application` testinde doğrulanır.

**Diğer güvenlik önlemleri**

- **CSRF:** Her formda gizli `csrf_token`; `before_request` içinde `secrets.compare_digest` ile karşılaştırılır.
- **SQL injection:** Tüm sorgular `?` parametreleri kullanır. Dinamik parçalar (ör. `WHERE a.applicant_id = ?` veya `j.employer_id = ?`) yalnızca koddaki sabit metinlerden seçilir, kullanıcıdan gelmez.
- **XSS:** Jinja2 tüm değişkenleri otomatik escape eder; `|safe` yalnızca koddaki sabit SVG ikonları için kullanılır. JS'de kullanıcı metni `textContent` ile eklenir.
- **Çerezler:** `HttpOnly`, `SameSite=Lax`; HTTPS'de `KIBU_SECURE_COOKIES=1` ile `Secure`.
- **Açık yönlendirme:** `next` parametresi yalnızca `/` ile başlayan site içi adreslere izin verir.
- **Dosya yükleme:** 2 MB sınırı (`MAX_CONTENT_LENGTH`), `.pdf` uzantısı **ve** `%PDF-` dosya imzası kontrolü, `secure_filename`, diskte rastgele `uuid4` adı, indirmede yetki kontrolü. Dosyalar `static/` altında değil `instance/uploads/` altında durur, yani doğrudan URL ile erişilemez.
- **Güvenlik başlıkları:** `X-Content-Type-Options: nosniff`, `X-Frame-Options: DENY`, `Referrer-Policy`.

## 6. Önemli tasarım kararları

| Karar | Neden |
|---|---|
| ORM yerine düz `sqlite3` | Öğrenciler SQL'i doğrudan görür ve sözlü sınavda açıklayabilir |
| Blueprint'lere bölme | Her ekip üyesi kendi dosyasında çalışabilir; dosyalar 100-150 satır civarında kalır |
| Flask-WTF / Flask-Login yerine kendi küçük `security.py` | Ek bağımlılık yok, CSRF ve oturum mantığı okunabilir |
| Mesajlar başvuruya bağlı | Proje fikri: "başvuruya bağlı iletişim". Yetki kontrolü tek fonksiyona iner |
| Alıcı (`recipient_id`) sunucuda hesaplanır | Formdan alınsaydı, kullanıcı rastgele birine mesaj gönderebilirdi |
| Mülakat kaydı durumu otomatik "Mülakat" yapar | İki işlem tek transaction'da (`with conn:`) yapılır; ya ikisi ya hiçbiri |
| İlan silme yerine yayından kaldırma | Bağlı başvuru/mesaj/mülakat geçmişi kaybolmaz |
| Kodlar İngilizce, etiketler Türkçe (`constants.py`) | Veritabanında `under_review`, ekranda "İnceleniyor"; dil değişirse veri değişmez |
| `UNIQUE(job_id, applicant_id)` + Python kontrolü | Python kontrolü güzel bir mesaj gösterir; veritabanı kısıtı çift tıklama gibi yarış durumlarında son güvencedir |
| Türkçe arama için `tr_lower` SQL fonksiyonu | SQLite'ın `LOWER`'ı "İ/ı" harflerini bilmez |
| Prototipin CSS'i korundu | Aynı renk değişkenleri, kart, pill, messenger ve modal stilleri; Flask'a taşınırken görsel kimlik kaybolmadı |
| Mobilde alt sekme çubuğu | iPhone uygulama deseni; 740 px altında kenar menü gizlenir |

## 7. Prototipten MVP'ye ne değişti?

| Prototip (`KIBU_Demo.html`) | MVP |
|---|---|
| Tüm sayfalar JS ile tek HTML'de üretiliyor | Her sayfa ayrı Jinja2 şablonu, gerçek URL'ler |
| Veri `localStorage`'da | SQLite veritabanı, sunucu yeniden başlasa da kalıcı |
| Sağ üstte "Aday / İşveren" değiştirici | Gerçek kayıt/giriş, şifre hash, oturum, rol kontrolü |
| Tek demo işveren (`employerId: 'demo'`) | Sınırsız işveren; her biri yalnızca kendi ilan/başvurularını görür |
| CV yalnızca dosya adı | Gerçek PDF yükleme, güvenli saklama, yetkili indirme |
| Mülakat yok | Mülakat planlama, iptal, bildirim, takvim listesi |
| Durumlar: Başvuru alındı/İnceleniyor/... | 5 durum: Beklemede, İnceleniyor, Mülakat, Kabul edildi, Reddedildi |
| `confirm()` tarayıcı penceresi | Tasarıma uygun özel onay modalı |
