# KİBU — İş fırsatların, tek yerde.

KİBU, Kıbrıs'taki iş arayanlarla işverenleri **tek bir platformda** buluşturan bir iş ilanı ve işe alım sistemidir.
İlan yayınlama, arama, başvuru, başvuru durumu takibi, mülakat planlama ve başvuruya bağlı mesajlaşma aynı sitede yapılır.

> **Ders:** AII020 — System Analysis & Design, Near East University
> **Ekip:** Harun Atansay (Proje Lideri & Sistem Analisti) · Mehmet Mayda (Backend & Veritabanı) ·
> Kerem Cem Ekizoğlu (Frontend & UI/UX) · Nevzat Berkan Tüylüoğlu (Frontend & JavaScript)

Bu klasör, `KIBU_Demo.html` prototipinin tasarımını koruyarak gerçek bir **Flask + SQLite** backend'e taşınmış MVP sürümüdür.
Prototipteki localStorage simülasyonu ve "Aday / İşveren" rol değiştirme düğmesi kaldırıldı; yerine gerçek hesaplar, şifre hash'leme ve oturum yönetimi geldi.

### Özellikler

**Herkes (giriş yapmadan):** ana sayfa, ilan arama (anahtar kelime + şehir + çalışma şekli, sayfalı), ilan detayı, herkese açık şirket sayfası, "Nasıl çalışır?".

**İş arayan:** kayıt/giriş/çıkış · profil (ad, şehir, yetenekler, hakkımda, telefon) · PDF CV yükleme/silme · ilana başvurma (isteğe bağlı not) · başvuru listesi ve durum zaman çizelgesi · başvuruyu geri çekme · mülakatı onaylama / "uygun değilim" · başvuruya bağlı mesajlaşma · bildirimler · şifre değiştirme.

**İşveren:** kayıt/giriş/çıkış · şirket profili · ilan oluşturma / düzenleme / yayından kaldırma / yeniden yayınlama · ilana ve duruma göre filtrelenen başvuru listesi · aday profili ve CV indirme · başvuru durumu güncelleme · mülakat planlama / iptal · adayın mülakat yanıtını görme · mesajlaşma · bildirimler · şifre değiştirme.

---

## 1. Kullanılan teknolojiler

| Katman | Teknoloji | Neden |
|---|---|---|
| Backend | Python 3, **Flask 3.1** | Küçük, öğrenmesi kolay web framework'ü |
| Veritabanı | **SQLite** + Python'un `sqlite3` modülü | Kurulum gerektirmez, tek dosya; SQL'i doğrudan görürsünüz (ORM yok) |
| Şablonlar | **Jinja2** | Flask'ın HTML şablon motoru; kullanıcı verisini otomatik escape eder |
| Frontend | HTML5, CSS3, **vanilla JavaScript** | Prototipin CSS'i temel alındı; framework yok |
| Güvenlik | `werkzeug.security` (scrypt hash), kendi CSRF kontrolümüz | Ek paket gerektirmez |
| Test | **pytest** + Flask test client | 46 otomatik test |

Bootstrap, React, ORM veya ek Flask eklentisi **kullanılmadı**; `requirements.txt` yalnızca `Flask` ve `pytest` içerir.

## 2. Kurulum (Windows / PowerShell)

Python 3.10+ gerekir. Proje klasöründe:

```powershell
py -m venv .venv
```

```powershell
.venv\Scripts\Activate.ps1
```

```powershell
pip install -r requirements.txt
```

> PowerShell betik çalıştırmayı engellerse: `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` veya sanal ortamı etkinleştirmeden `.venv\Scripts\python.exe` ile komutları çalıştırın.

macOS / Linux: `python3 -m venv .venv && source .venv/bin/activate && pip install -r requirements.txt`

## 3. Uygulamayı başlatma

```powershell
flask --app app run --debug
```

veya

```powershell
python app.py
```

Tarayıcıda **http://127.0.0.1:5000** adresini açın.

## 4. Veritabanı

- Veritabanı dosyası: `instance/kibu.sqlite3` (git'e eklenmez).
- **Otomatik:** Uygulama her açılışta `database/schema.sql` dosyasını çalıştırır. Tablolar `CREATE TABLE IF NOT EXISTS` ile oluşturulduğu için **mevcut veri silinmez**.
- **Demo verisi:** Veritabanı boşsa ilk açılışta kurgusal şirketler, ilanlar ve bir demo aday eklenir (`kibu/seed.py`).

Elle yönetmek için:

```powershell
flask --app app init-db
```

```powershell
flask --app app seed-db
```

Tüm veriyi silip sıfırdan başlamak için (onay sorar):

```powershell
flask --app app init-db --reset
```

## 5. Testleri çalıştırma

```powershell
python -m pytest -v
```

Testler her seferinde **geçici** bir veritabanı kullanır; `instance/kibu.sqlite3` dosyanıza dokunmaz.
Son çalıştırma sonucu (28 Kasım 2026, Python 3.14, Windows 11): **46 passed**.

## 6. Demo kullanımı

Yerel geliştirme sunucusunda (`python app.py` veya `flask --app app run --debug`)
**Giriş yap** sayfasından **Demo aday olarak gir** ya da **Demo işveren olarak gir**
düğmesine basın. Hazır ilan için demo başvurusu ilk hızlı girişte oluşturulur ve
iki hesap da aynı başvuru ekranına yönlendirilir. İki rolü aynı anda denemek için
normal ve gizli tarayıcı pencerelerini kullanın.

Demo hesaplarının tamamının şifresi `kibu/seed.py` içindeki `DEMO_PASSWORD` değeridir (`KibuDemo2026`). Bu yalnızca yerel sınıf demosu içindir.

| Rol | E-posta |
|---|---|
| İşveren — Mavi Kıyı Otel (Girne) | `mavikiyi@kibu.test` |
| İşveren — AdaTek Çözümler (Lefkoşa) | `adatek@kibu.test` |
| İşveren — Portakal Kahve (Gazimağusa) | `portakal@kibu.test` |
| İşveren — Kuzey Nokta (Lefkoşa) | `kuzeynokta@kibu.test` |
| İş arayan — Demo Aday | `aday@kibu.test` |

**Önerilen sunum akışı** (iki ayrı tarayıcı veya bir normal + bir gizli pencere kullanın, böylece iki kullanıcı aynı anda açık kalır):

1. **İşveren** (`mavikiyi@kibu.test`) → *İlanlarım* → **İlan oluştur** → formu doldurup yayınla.
2. **Aday** (`aday@kibu.test`) → *İş ilanları* → ara/filtrele → ilanı aç → **Bu ilana başvur**.
3. **İşveren** → *Başvurular* → başvuruyu **İncele** → durumu "İnceleniyor" yap.
4. **İşveren** → aynı sayfada **Mülakat planla** → tarih/saat/yer gir.
5. **Aday** → zil ikonunda bildirim → *Mülakatlar* sayfasında detaylar.
6. **Aday** → *Mesajlar* → işverene mesaj yaz; **İşveren** → *Mesajlar* → yanıtla.
7. Flask'ı durdurup yeniden başlatın → tüm veriler duruyor (kalıcılık).

## 7. Manuel frontend test listesi

| # | Kontrol | Beklenen |
|---|---|---|
| 1 | Kayıt sayfasında "İşveren"i seç | "Ad soyad" gizlenir, "Şirket adı" görünür |
| 2 | Kayıtta şifreleri farklı gir, alandan çık | Alanın altında "Şifreler eşleşmiyor." |
| 3 | Boş formu gönder | Sayfa gönderilmez, kırmızı alanlar + hata bildirimi (toast) |
| 4 | Başarılı giriş | Sağ altta yeşil kenarlı bildirim, 4 sn sonra kaybolur |
| 5 | İlanlar sayfasında şehir seç | Form otomatik gönderilir, URL `?location=...` olur |
| 6 | İlan detayında "Bu ilana başvur" | Modal açılır; Esc veya dış alana tıklayınca kapanır |
| 7 | İşveren: "Yayından kaldır" | Onay penceresi çıkar; "Vazgeç" hiçbir şey yapmaz |
| 8 | İşveren: başvuru listesinde durum seçimi | Seçince kaydedilir, bildirim çıkar |
| 9 | Mesajlarda Enter / Shift+Enter | Enter gönderir, Shift+Enter yeni satır |
| 10 | Okunmamış mesaj | Menüde ve alt sekmede sayı rozeti, üstte kırmızı nokta |
| 11 | Profil: .txt veya 2 MB üstü dosya seç | Yükleme yapılmadan uyarı verilir |
| 12 | Tarayıcı genişliği < 740 px (telefon) | Kenar menü gizlenir, iPhone tarzı alt sekme çubuğu çıkar |
| 13 | JavaScript kapalıyken başvuru / mesaj / durum değişikliği | Formlar yine çalışır (mülakat modalı ve onay penceresi JS gerektirir) |
| 14 | Başka bir kullanıcının `/applications/<id>` adresi | "Erişim engellendi" (403) sayfası |
| 15 | Aday: başvuru detayında "Onayla" (mülakat) | Yeşil "Aday onayladı" etiketi; işverene bildirim |
| 16 | Aday: "Başvuruyu geri çek" | Onay penceresi → durum "Geri çekildi", işverende durum seçimi kaybolur |
| 17 | Profil: şifre değiştir (yanlış mevcut şifre) | "Mevcut şifre hatalı." bildirimi, şifre değişmez |
| 18 | İlan detayında şirket linki | Şirket sayfası ve şirketin diğer açık ilanları |
| 19 | 10'dan fazla ilan varken `/jobs` | "Sayfa 1 / 2", Önceki/Sonraki düğmeleri filtreleri korur |

## 8. Proje yapısı

```
KIBU/
├── app.py                  # Giriş noktası: create_app()
├── requirements.txt
├── database/schema.sql     # Tüm tablolar, kısıtlar, indeksler
├── kibu/
│   ├── __init__.py         # Application factory, ayarlar, hata sayfaları
│   ├── db.py               # SQLite bağlantısı, yardımcılar, CLI komutları
│   ├── security.py         # Giriş/rol kontrolü, CSRF, güvenli yönlendirme
│   ├── validators.py       # Sunucu tarafı form doğrulama
│   ├── services.py         # Ortak sorgular + nesne seviyesinde yetki kontrolü
│   ├── templating.py       # Jinja filtreleri, rol bazlı menü
│   ├── constants.py        # Şehirler, çalışma şekilleri, durumlar
│   ├── seed.py             # Kurgusal demo verisi
│   └── routes/             # Blueprint'ler: auth, main, seeker, employer,
│                           #   applications, messages, profile
├── templates/              # Jinja2 HTML şablonları (base.html + sayfalar)
├── static/css/style.css    # Prototipten türetilmiş tasarım
├── static/js/main.js       # Toast, modal, onay, doğrulama, sohbet
├── tests/                  # conftest.py + test_app.py (46 test)
└── docs/
    ├── ARCHITECTURE.md     # Uygulama mimarisi ve veri modeli
    └── TEAM_LEARNING_GUIDE.md
```

[Mimari rehberi](docs/ARCHITECTURE.md) ve [ekip çalışma rehberi](docs/TEAM_LEARNING_GUIDE.md).

## 9. Bilinen sınırlamalar (dürüst değerlendirme)

Bu bir **akademik demo/MVP**'dir; üretim ortamı için güvenli olduğu iddia edilmez.

- **iPhone prototipi:** `KIBU_iPhone_Demo.html` dosyası bu bilgisayarda bulunamadı. Mobil tasarım, masaüstü prototipinin `@media` kuralları ve yaygın iPhone alt sekme çubuğu deseni temel alınarak yapıldı. Dosya paylaşılırsa mobil görünüm ona göre güncellenebilir.
- **Mesajlaşma gerçek zamanlı değildir:** Yeni mesaj için sayfa yenilenmelidir (WebSocket yok).
- **E-posta yok:** Şifre sıfırlama, e-posta doğrulama ve e-posta bildirimleri yoktur. Bildirimler yalnızca site içidir.
- **Giriş denemesi sınırı (rate limiting) yok:** Kaba kuvvet şifre denemelerine karşı koruma eklenmedi.
- **HTTPS yok:** Yerel geliştirme sunucusu HTTP kullanır. Gerçek yayında HTTPS + `KIBU_SECURE_COOKIES=1` gerekir.
- **Flask geliştirme sunucusu** üretim için uygun değildir (gunicorn/waitress gibi bir WSGI sunucusu gerekir).
- **Content-Security-Policy** başlığı eklenmedi (şablonlarda birkaç satır içi `style` var).
- İlanlar silinmez, yalnızca **yayından kaldırılır** (bağlı başvuru ve mesajlar korunsun diye). Hesap silme özelliği yoktur.
- Geri çekilen bir başvurunun ardından aynı ilana yeniden başvurulamaz (`UNIQUE(job_id, applicant_id)`).
- **Şema göçü (migration) yok:** `schema.sql` değiştirilirse eski bir `instance/kibu.sqlite3` yeni sütunları almaz. Bu durumda `flask --app app init-db --reset` ile veritabanını yeniden oluşturun.
- Saatler sunucunun yerel saatiyle kaydedilir; saat dilimi dönüşümü yapılmaz.
- SQLite aynı anda çok sayıda yazma işlemi için tasarlanmamıştır; sınıf demosu için yeterlidir.

## İNTERVİEW ve görüntülü mülakat

İşveren, başvuru detayından mülakat planlarken **KİBU görüntülü görüşme** türünü seçer.
Aday daveti onayladıktan sonra iki taraf da **İNTERVİEW** sekmesindeki odayı açabilir.
Oda, planlanan saatten 15 dakika önce açılır ve başlangıçtan 2 saat sonra kapanır.
Tarayıcı, katılım sırasında kamera ve mikrofon izni ister.

Canlı ortamda uygulamayı HTTPS ile sunun. Yerel geliştirmede localhost kullanılabilir.
İki tarayıcı WebRTC ile bağlanır. KİBU sunucusu bağlantı bilgilerini iletir ve
görüntü veya ses kaydı tutmaz. Varsayılan STUN adresi
`stun:stun.l.google.com:19302` olup `KIBU_STUN_URL` ile değiştirilebilir.
Doğrudan bağlantının engellendiği ağlar için TURN hizmeti kullanın.
`KIBU_TURN_URL`, `KIBU_TURN_USERNAME` ve `KIBU_TURN_CREDENTIAL` ortam
değişkenlerini ayarlayın. TURN bilgileri katılımcı tarayıcılarına iletilir.
