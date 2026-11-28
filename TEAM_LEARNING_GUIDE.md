# KİBU — Ekip Öğrenme Rehberi

Bu rehber kodun **nasıl çalıştığını** her ekip üyesinin sorumluluğuna göre açıklar.
Sözlü sınavda "bu kod ne yapıyor?" sorusuna cevap verebilmeniz hedeflenir.
Önce herkes **Bölüm 0**'ı okumalı; sonra kendi bölümüne geçmeli.

---

## 0. Herkes için: Bir isteğin yolculuğu

C'de `main()` programın başlangıcıdır. Flask'ta program sürekli çalışır ve **her HTTP isteğinde** ilgili fonksiyonu çağırır.

Örnek: Aday "Bu ilana başvur" butonuna basıyor.

```
1. Tarayıcı:  POST /seeker/jobs/3/apply   (form: csrf_token, note)
2. Flask:     load_logged_in_user()  → g.user = {id: 7, role: 'seeker'}
3. Flask:     csrf_protect()         → token doğru mu? değilse 400
4. Flask:     URL eşleşmesi → kibu/routes/seeker.py :: apply(job_id=3)
5. apply():   @role_required("seeker") → aday mı? değilse 403
6. apply():   validate_application(request.form) → not ≤ 1000 karakter mi?
7. apply():   SELECT ... → ilan var mı, zaten başvurmuş mu?
8. apply():   INSERT INTO applications ... ; bildirim oluştur
9. apply():   flash("Başvurunuz gönderildi") ; redirect("/applications/12")
10. Tarayıcı: GET /applications/12 → detail() → render_template("application_detail.html")
11. main.js:  flash mesajını toast olarak gösterir, 4 sn sonra gizler
```

Bu 11 adımı anlayan herkes projenin %80'ini anlamış demektir.

---

## 1. Harun — Proje Lideri & Sistem Analisti

**Odak:** mimari, gereksinimler, use case'ler, entegrasyon, test.

### 1.1 Aktörler ve use case'ler

| Aktör | Use case | Route |
|---|---|---|
| Ziyaretçi | İlanları gör, ara, filtrele | `GET /jobs`, `GET /jobs/<id>` |
| Ziyaretçi | Kayıt ol / giriş yap | `/register`, `/login` |
| İş arayan | Başvur | `POST /seeker/jobs/<id>/apply` |
| İş arayan | Başvuru durumunu takip et | `GET /applications`, `/applications/<id>` |
| İş arayan | Profil düzenle, CV yükle | `/profile`, `/profile/cv` |
| İşveren | İlan oluştur / düzenle / yayından kaldır | `/employer/jobs/...` |
| İşveren | Başvuruları incele, durum güncelle | `/applications`, `POST .../status` |
| İşveren | Mülakat planla / iptal et | `POST .../interviews`, `POST /interviews/<id>/cancel` |
| Her iki rol | Başvuruya bağlı mesajlaşma | `/messages`, `POST .../messages` |
| Her iki rol | Bildirimleri gör | `/notifications` |

### 1.2 Başvuru durum diyagramı (state machine)

```
            ┌──────────────── İşveren durum seçer ─────────────────┐
            ▼                                                      │
 [pending] ──▶ [under_review] ──▶ [interview] ──▶ [accepted]       │
 Beklemede     İnceleniyor        Mülakat          Kabul edildi    │
     └──────────────┴─────────────────┴──────────▶ [rejected] ◀───┘
                                                    Reddedildi
```
- Mülakat planlanınca durum **otomatik** `interview` olur.
- Reddedilen veya geri çekilen başvuruya mülakat planlanamaz.
- Aday, açık bir başvuruyu (Beklemede / İnceleniyor / Mülakat) **geri çekebilir** → `withdrawn` ("Geri çekildi"). Bu durumu yalnızca aday seçebilir; açık mülakatlar otomatik iptal olur.
- Aday her mülakat önerisini **Onayla** veya **Uygun değilim** ile yanıtlar (`interviews.applicant_response`).
- Her durum değişikliği adaya **bildirim** oluşturur.

### 1.3 Bileşenler nasıl konuşur?

```
templates (Kerem)  ──form POST──▶  routes (Mehmet)  ──SQL──▶  SQLite (Mehmet)
     ▲                                  │
     └──── render_template(...) ◀───────┘
main.js (Berkan): formu göndermeden önce kontrol eder, sonuçta toast gösterir
```

Entegrasyonun "sözleşmesi" **form alanlarının adlarıdır**. Örneğin `job_form.html` içinde `name="employment_type"` yazıyorsa, `validators.py` de `form.get("employment_type")` okumalıdır. Birisi adı değiştirirse diğer taraf bozulur → testler bunu yakalar.

### 1.4 Test stratejisi

- `tests/conftest.py`: her test için **geçici veritabanı** (`tmp_path`) ile yeni uygulama oluşturur. Testler birbirini etkilemez.
- CSRF testlerde de **açık**; `post()` yardımcısı token'ı oturumdan okur — tıpkı tarayıcı gibi.
- Fixture zinciri: `employer` → `job_id` → `seeker` → `application_id`. Bir test `application_id` isterse pytest önce işvereni kaydeder, ilan açar, adayı kaydeder ve başvurur.

```python
def test_other_employer_cannot_view_or_change_application(app, application_id, make_client):
    rival = make_client()                                   # ikinci bir tarayıcı
    register(rival, "employer", "rival@example.com", "Rakip Ltd")
    assert rival.get(f"/applications/{application_id}").status_code == 403
```

Çalıştırma: `python -m pytest -v` → 46 test. Sınav öncesi bir kez çalıştırıp çıktıyı gösterin.

**Çalışılacak konular:** use case diyagramı, ER diyagramı, HTTP istek/yanıt döngüsü, birim test vs. entegrasyon testi, pytest fixture.

---

## 2. Mehmet — Backend Developer & Veritabanı

**Odak:** Python fonksiyonları, Flask route'ları, HTTP metotları, SQL, ilişkiler, kimlik doğrulama, mesajlaşma backend'i.

### 2.1 Route nedir?

```python
bp = Blueprint("employer", __name__, url_prefix="/employer")

@bp.route("/jobs/new", methods=["GET", "POST"])   # URL + izin verilen metotlar
@role_required("employer")                         # decorator: önce bu çalışır
def new_job():
    if request.method == "POST":                   # form gönderildi
        form, errors = validate_job(request.form)
        if not errors:
            execute("INSERT INTO jobs (...) VALUES (?, ?, ...)", (...))
            return redirect(url_for("main.job_detail", job_id=job_id))
    return render_template("job_form.html", form=form, errors=errors)   # GET veya hatalı POST
```

- **GET** = sayfayı göster. Veri değiştirmez. Arama da GET'tir (`/jobs?q=barista`), çünkü sonuç linkle paylaşılabilir.
- **POST** = veri değiştir (kayıt, başvuru, mesaj). Her POST CSRF token'ı taşır.
- `url_for("main.job_detail", job_id=5)` → `/jobs/5`. URL'leri elle yazmak yerine fonksiyon adını kullanırız; URL değişse bile linkler bozulmaz.

### 2.2 Decorator (C'deki karşılığı: fonksiyonu saran fonksiyon)

```python
def role_required(role):
    def decorator(view):
        @wraps(view)
        def wrapped(*args, **kwargs):
            if g.user is None:
                return redirect(url_for("auth.login", next=request.path))
            if g.user["role"] != role:
                abort(403)
            return view(*args, **kwargs)     # kontrol geçti → asıl fonksiyonu çağır
        return wrapped
    return decorator
```

### 2.3 Parametreli sorgu (SQL injection'a karşı)

```python
# YANLIŞ — asla yapmayın:
sql = "SELECT * FROM users WHERE email = '" + email + "'"
# email = "' OR '1'='1"  girilirse tüm kullanıcılar döner!

# DOĞRU — projedeki her sorgu böyle:
query_one("SELECT * FROM users WHERE email = ?", (email,))
```
`?` yerine konan değer SQLite tarafından **veri** olarak işlenir, asla SQL kodu olarak çalışmaz.

Dinamik arama sorgusu (`routes/main.py :: search_jobs`) sadece **sabit** parçaları birleştirir, değerleri `params` listesine koyar:

```python
sql = "SELECT * FROM jobs WHERE is_active = 1"
params = []
if location in LOCATIONS:          # beyaz liste kontrolü
    sql += " AND location = ?"
    params.append(location)
```

### 2.4 JOIN ile ilişkili veriyi okuma

```sql
SELECT a.*, j.title AS job_title, j.employer_id, sp.full_name AS applicant_name
FROM applications a
JOIN jobs j             ON j.id = a.job_id            -- başvuru → ilan
JOIN seeker_profiles sp ON sp.user_id = a.applicant_id -- başvuru → aday profili
WHERE j.employer_id = ?                                 -- sadece BENİM ilanlarım
```
Bu sorgu (`services.APPLICATION_SELECT`) işverenin başvuru listesinde kullanılır. `WHERE j.employer_id = ?` satırı, bir işverenin başka şirketin adaylarını görmesini engeller.

### 2.5 Transaction (ya hep ya hiç)

```python
with conn:   # blok hatasız biterse COMMIT, hata olursa ROLLBACK
    cur = conn.execute("INSERT INTO users ...")
    conn.execute("INSERT INTO seeker_profiles (user_id, ...) VALUES (?, ...)", (cur.lastrowid, ...))
```
Kullanıcı satırı eklenip profil eklenemezse, yarım kalmış bir hesap oluşmaz.

### 2.6 Şifre hash'leme

```python
generate_password_hash("Gizli123")   # → 'scrypt:32768:8:1$Xy...$9af...'  (her seferinde farklı salt)
check_password_hash(stored_hash, "Gizli123")   # → True
```
Hash tek yönlüdür: hash'ten şifre geri hesaplanamaz. Veritabanı çalınsa bile şifreler açığa çıkmaz.

### 2.7 Mesajlaşma backend'i

```python
@bp.route("/applications/<int:application_id>/messages", methods=["POST"])
@login_required
def send(application_id):
    app_row = get_application_for_user(application_id, g.user)   # katılımcı değilse 403
    data, errors = validate_message(request.form)
    if not errors:
        execute("INSERT INTO messages (application_id, sender_id, recipient_id, body, created_at) VALUES (?, ?, ?, ?, ?)",
                (application_id, g.user["id"], other_participant_id(app_row, g.user), data["body"], now_str()))
    return redirect(url_for("messages.inbox", app=application_id))
```
- `recipient_id` formdan **alınmaz**; sunucu "karşı taraf kim?" sorusunu başvurudan hesaplar.
- Okunmamış sayısı: `SELECT COUNT(*) FROM messages WHERE recipient_id = ? AND is_read = 0`.
- Sohbet açıldığında: `UPDATE messages SET is_read = 1 WHERE application_id = ? AND recipient_id = ?`.

**Çalışılacak konular:** HTTP metotları ve durum kodları (200, 302, 400, 403, 404), SQL JOIN, PRIMARY/FOREIGN KEY, UNIQUE, CHECK, transaction, hash vs. şifreleme, Flask `session` ve `g`.

---

## 3. Kerem — Frontend Developer & UI/UX

**Odak:** HTML yapısı, CSS düzenleri, responsive tasarım, Jinja şablonları, kullanıcı akışları, form sunumu.

### 3.1 Şablon kalıtımı (template inheritance)

`base.html` iskelettir: kenar menü, üst bar, içerik alanı, alt sekme çubuğu, toast'lar, onay modalı.
Diğer sayfalar sadece `content` bloğunu doldurur:

```jinja
{% extends "base.html" %}
{% import "_macros.html" as ui with context %}
{% block title %}İş ilanları{% endblock %}
{% block content %}
  <h1 class="page-title">Sıradaki fırsatın burada olabilir.</h1>
  {% for job in jobs %}{{ ui.job_card(job) }}{% endfor %}
{% endblock %}
```

### 3.2 Jinja söz dizimi

| Söz dizimi | Anlamı | Örnek |
|---|---|---|
| `{{ ... }}` | Değeri yaz (otomatik HTML escape) | `{{ job.title }}` |
| `{% ... %}` | Kontrol (if, for, set) | `{% if current_user %}` |
| `x|filtre` | Değeri dönüştür | `{{ a.status|status_label }}` → "İnceleniyor" |
| `{% for ... %}{% else %}` | Liste boşsa `else` çalışır | Boş durum (empty state) için |
| `{% macro %}` | Tekrar kullanılabilir HTML fonksiyonu | `ui.job_card(job)`, `ui.status_pill(status)` |

**Escape neden önemli?** Bir kullanıcı mesajına `<script>alert(1)</script>` yazarsa Jinja bunu `&lt;script&gt;...` olarak yazar; tarayıcı metin olarak gösterir, çalıştırmaz (bkz. `test_message_html_is_escaped`).

### 3.3 Form sunumu ve sunucu hataları

```jinja
<div class="formgroup">
  <label for="title">Pozisyon adı</label>
  <input id="title" class="field{{ ui.invalid(errors, 'title') }}" name="title"
         value="{{ form.get('title', '') }}" minlength="3" maxlength="100" required>
  {{ ui.field_error(errors, 'title') }}
</div>
```
- `label for` + `input id` eşleşmesi: label'a tıklayınca alan seçilir, ekran okuyucular alanı tanır.
- Hata varsa Flask formu **girilen değerlerle** tekrar gösterir (`value="{{ form.get(...) }}"`), kullanıcı her şeyi baştan yazmaz.
- Her POST formunda `{{ ui.csrf() }}` bulunmalı; yoksa Flask 400 döner.

### 3.4 CSS düzeni (prototipten)

- **Renk değişkenleri** (`:root { --blue:#4258e8; ... }`) tek yerde tanımlıdır. Mavi tonu değişecekse sadece bir satır değişir.
- **Kabuk:** `.sidebar` sabit (`position:fixed`, 250 px), `.pagewrap` onun yanında (`margin-left:250px`).
- **Kartlar:** `.cards { display:grid; grid-template-columns:repeat(2, minmax(0,1fr)); }` → iki sütun.
- **Detay sayfaları:** `.detail-grid { grid-template-columns: minmax(0,1fr) 320px; }` → içerik + sağ panel.
- **Pill renkleri:** `.pill.blue/.green/.yellow/.red`; durumun rengi `constants.APPLICATION_STATUSES` içinden gelir.

### 3.5 Responsive tasarım

```css
@media (max-width:1100px) { .sidebar{width:210px} .cards{grid-template-columns:1fr} }
@media (max-width:740px) {
  .sidebar{display:none}                 /* kenar menü gizlenir      */
  .tabbar{display:flex; position:fixed; bottom:0}   /* iPhone tarzı alt sekmeler */
  .cards,.formgrid,.detail-grid{grid-template-columns:1fr}  /* tek sütun */
  .content{padding-bottom:calc(var(--tabbar-h) + 34px + env(safe-area-inset-bottom))}
}
```
`env(safe-area-inset-bottom)`: iPhone'un alt "home" çizgisinin altına içerik kaymasını önler (`viewport-fit=cover` ile birlikte).
Menü öğeleri `templating.navigation_for()` içinde tanımlıdır; `mobile=False` olanlar (ör. Mülakatlar) alt çubukta gösterilmez, panellerden erişilir.

### 3.6 Kullanıcı akışında tasarım kararları

- Her liste için **boş durum** (`ui.empty_state`): kullanıcıya ne yapacağını söyleyen bir buton içerir.
- Başvuru detayında **zaman çizelgesi** (`.timeline`): aday sürecin neresinde olduğunu görür.
- Hata sayfaları (`error.html`) aynı tasarımı kullanır: 403 🔒, 404 🧭.

**Çalışılacak konular:** CSS Grid ve Flexbox, media query, CSS değişkenleri, semantik HTML (`<nav>`, `<main>`, `<article>`, `<label>`), erişilebilirlik (aria-label, odak görünürlüğü), Jinja kalıtım ve makrolar.

---

## 4. Berkan — Frontend Developer & JavaScript

**Odak:** JavaScript fonksiyonları, DOM, event listener'lar, form doğrulama, etkileşimli öğeler, bildirimler.

> **Kural:** JavaScript yalnızca deneyimi iyileştirir. Güvenlik kararlarını Flask verir. JS kapalı olsa bile başvuru, mesaj ve durum formları çalışır.

### 4.1 Başlangıç

```js
document.addEventListener('DOMContentLoaded', () => {
  initToasts(); initModals(); initConfirmForms(); initValidation(); /* ... */
});
```
`DOMContentLoaded`: HTML tamamen okunduktan sonra çalışır; `querySelector` artık öğeleri bulabilir. Script `defer` ile yüklendiği için sayfanın açılmasını da bekletmez.

### 4.2 Toast bildirimleri (Flask flash → JS)

Flask: `flash("İlan yayınlandı!", "success")` → `base.html` bunu `<div class="toast visible toast-success">` olarak basar.
JS sadece zamanlayıcı ve kapatma düğmesi ekler:

```js
function initToasts() {
  document.querySelectorAll('.toast').forEach((toast, index) => {
    const hide = () => { toast.classList.remove('visible'); setTimeout(() => toast.remove(), 250); };
    toast.querySelector('.toast-close')?.addEventListener('click', hide);
    setTimeout(hide, 4200 + index * 600);
  });
}
```
JS'den yeni toast oluştururken metin `textContent` ile eklenir, `innerHTML` ile **değil** (XSS'e karşı).

### 4.3 Modal pencereler

```html
<button data-modal-open="apply-modal">Bu ilana başvur</button>
<div class="modal-overlay" id="apply-modal" hidden> ... <button data-modal-close>×</button> </div>
```
```js
document.querySelectorAll('[data-modal-open]').forEach(btn => {
  btn.addEventListener('click', () => openModal(document.getElementById(btn.dataset.modalOpen)));
});
```
- `data-*` öznitelikleri HTML ile JS arasındaki bağlantıdır: `data-modal-open="apply-modal"` → `btn.dataset.modalOpen`.
- Esc tuşu, dış alana tıklama ve × düğmesi modalı kapatır; odak açan butona geri döner (klavye kullanıcıları için).

### 4.4 Onay penceresi (event'i durdurup sonra tekrar göndermek)

```js
form.addEventListener('submit', e => {
  if (form.dataset.confirmed === 'yes') return;   // ikinci seferde engelleme
  e.preventDefault();                             // ilk gönderimi durdur
  pendingForm = form;
  openModal(dialog);
});
okButton.addEventListener('click', () => {
  pendingForm.dataset.confirmed = 'yes';
  pendingForm.requestSubmit();                    // formu yeniden gönder
});
```
Kullanım: `<form method="post" data-confirm="Bu ilan yayından kaldırılacak.">`.

### 4.5 Form doğrulama

Tarayıcının yerleşik `validity` nesnesi + bizim özel kurallarımız:

```js
function fieldMessage(el) {
  const v = el.validity;
  if (v.valueMissing) return 'Bu alan zorunludur.';
  if (v.tooShort)     return `En az ${el.minLength} karakter girin.`;
  if (el.dataset.match) {                               // şifre tekrarı
    const other = document.getElementById(el.dataset.match);
    if (other && el.value !== other.value) return 'Şifreler eşleşmiyor.';
  }
  if (el.hasAttribute('data-future') && new Date(el.value) <= new Date()) return 'Gelecekte bir tarih seçin.';
  return '';
}
```
- `blur` (alandan çıkınca) kontrol eder, hatalıysa `input` (her tuşta) tekrar kontrol eder.
- `submit` sırasında hatalı alan varsa `e.preventDefault()` ile gönderim durur, ilk hatalı alana odaklanılır.
- Aynı kurallar `validators.py` içinde **tekrar** kontrol edilir — çünkü kötü niyetli biri JS'yi atlayıp doğrudan POST gönderebilir.

### 4.6 Diğer etkileşimler

| Fonksiyon | Ne yapar |
|---|---|
| `initAutoSubmit` | `<select data-autosubmit>` değişince formu gönderir (filtreler, başvuru durumu) |
| `initRolePicker` | Kayıtta "Aday/İşveren" seçimine göre ad/şirket alanını gösterir, `required`'ı ayarlar |
| `initChat` | Sohbeti en alta kaydırır; Enter = gönder, Shift+Enter = yeni satır; textarea otomatik büyür |
| `initCharCounters` | `maxlength`'li textarea'ların altına "120 / 1000" sayacı ekler |
| `initCvInput` | Seçilen dosya PDF değilse veya 2 MB'ı aşıyorsa yüklemeden uyarır |
| `preventDoubleSubmit` | Gönderimden sonra butonu devre dışı bırakır (çift başvuru/mesaj önlenir) |

**Çalışılacak konular:** DOM seçiciler (`querySelector`), `addEventListener`, event nesnesi ve `preventDefault`, `dataset`, arrow function, template literal, `classList`, `textContent` vs `innerHTML`, Constraint Validation API.

---

## 5. Sözlü sınav için hızlı soru-cevap

| Soru | Kısa cevap |
|---|---|
| Şifreler nasıl saklanıyor? | Hash (scrypt + salt) olarak; `werkzeug.security`. Düz metin yok. |
| Bir işveren başka şirketin başvurusunu görebilir mi? | Hayır. `get_application_for_user` 403 döner; listeler `WHERE j.employer_id = ?` ile filtrelenir. |
| Aynı ilana iki kez başvurulabilir mi? | Hayır. Python kontrolü + veritabanında `UNIQUE(job_id, applicant_id)`. |
| CSRF nedir, nasıl önlediniz? | Başka sitenin kullanıcı adına form göndermesi. Her formda gizli, oturuma bağlı rastgele token. |
| SQL injection nasıl önlendi? | Tüm sorgularda `?` parametreleri. |
| Veriler nerede, kalıcı mı? | `instance/kibu.sqlite3`; sunucu yeniden başlasa da kalır (`test_data_survives_app_restart`). |
| Mesajlar gerçek zamanlı mı? | Hayır; sayfa yenilenince görünür. WebSocket bilinçli olarak kapsam dışı bırakıldı. |
| Mobil tasarım nasıl? | Aynı HTML; 740 px altında CSS media query kenar menüyü gizler, alt sekme çubuğunu gösterir. |
| Test sayısı ve sonucu? | 46 pytest testi; `python -m pytest -v` ile çalıştırılır. |
