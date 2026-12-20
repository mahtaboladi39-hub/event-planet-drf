# Event Planet

سامانهٔ مدیریت و کشف رویدادها با Django REST Framework، PostgreSQL و Docker، به‌همراه رابط فارسی ساخته‌شده با HTML، CSS و JavaScript.

## اجرا با Docker

1. فایل نمونه را کپی کنید و در صورت نیاز مقادیرش را تغییر دهید:

   ```powershell
   Copy-Item .env.example .env
   ```

2. پروژه را اجرا کنید:

   ```bash
   docker compose up --build
   ```

   سرویس Django پس از آماده‌شدن PostgreSQL، migrationها را اجرا می‌کند و روی `http://localhost:8000` در دسترس است.

3. برای ساخت مدیر:

   ```bash
   docker compose exec web python manage.py createsuperuser
   ```

با `docker compose down` سرویس‌ها متوقف می‌شوند و دادهٔ پایگاه داده در volume نام‌دار باقی می‌ماند؛ برای حذف عمدی آن باید جداگانه `docker compose down -v` اجرا شود.

پنل مدیریت در `/admin/` قرار دارد. مقدارهای `.env`: `APP_ENV`, `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` و `DB_PORT` هستند. مقدارهای پیش‌فرض فایل نمونه فقط برای اجرای محلی‌اند و نباید در استقرار واقعی استفاده شوند.

برای production مقدار `APP_ENV=production`، `DEBUG=False`، دامنه‌های واقعی در `ALLOWED_HOSTS`، رمزهای مستقل پایگاه داده و یک کلید تصادفی حداقل ۵۰ کاراکتری تعیین کنید (برای نمونه با `python -c "import secrets; print(secrets.token_urlsafe(50))"`). برنامه در صورت وجود کلید نمونه/ضعیف، میزبان خالی یا رمزهای پیش‌فرض توسعه اجرا نمی‌شود. در production، TLS را در reverse proxy فعال کنید.

برای اجرای بررسی‌ها روی سیستم توسعه:

```powershell
.\.venv\Scripts\python.exe manage.py check
.\.venv\Scripts\python.exe manage.py makemigrations --check --dry-run --settings=config.test_settings
.\.venv\Scripts\python.exe manage.py test --settings=config.test_settings
```

تنظیمات تست از SQLite استفاده می‌کند تا تست‌ها بدون PostgreSQL محلی اجرا شوند. قفل هم‌زمانی ظرفیت فقط روی PostgreSQL یا دیتابیسی با `SELECT FOR UPDATE` واقعی قابل آزمایش است.

برای اجرای همان suite روی PostgreSQL کانتینر و شامل تست هم‌زمانی ظرفیت:

```bash
docker compose exec web python manage.py test
```

برای هر ایمیل می‌توان یک حساب `PARTICIPANT` و یک حساب جداگانهٔ `ORGANIZER` ساخت. هر کدام رمز، شناسه و توکن خودش را دارد؛ در فرم ورود، نوع حساب را انتخاب کنید. برای سازگاری با API قدیمی، اگر ایمیل فقط به یک نوع حساب تعلق داشته باشد، ورود بدون `role` هم پذیرفته می‌شود. ارسال `is_organizer`, `is_staff` یا `is_superuser` در ثبت‌نام عمومی رد می‌شود. `createsuperuser` همچنان حساب مدیر می‌سازد.

## تصمیم‌های طراحی

- ثبت‌نام برای کل رویداد است و هر شرکت‌کننده برای هر رویداد حداکثر یک ثبت‌نام فعال دارد؛ پس از لغو، تا وقتی رویداد `PUBLISHED` است امکان ثبت‌نام دوباره وجود دارد و زمان ثبت‌نام تازه می‌شود. لغو حتی پس از بسته‌شدن یا پایان رویداد مجاز است.
- ارسال بازخورد فقط برای شرکت‌کنندهٔ دارای ثبت‌نام فعال و پس از `FINISHED` ممکن است؛ ثبت‌نام لغوشده واجد شرایط نیست. شرکت‌کننده فقط بازخورد خودش و برگزارکنندهٔ رویداد همهٔ بازخوردهای رویداد خودش را می‌بیند.
- نتیجه فقط برای شرکت‌کنندهٔ دارای ثبت‌نام فعال و پس از `FINISHED` قابل انتشار است؛ API عمومی نتایج را پس از پایان رویداد نمایش می‌دهد. `rank` در صورت ارسال از ۱ شروع می‌شود و مدل عمومی رتبه، امتیاز اختیاری و یادداشت دارد.
- ظرفیت در سطح رویداد نگهداری و هنگام ثبت‌نام با قفل تراکنشی بررسی می‌شود.
- هر رویداد یک دسته‌بندی دارد: آموزش و کارگاه، فناوری و خلاقیت، هنر و فرهنگ، ورزش و سلامت، کسب‌وکار و شبکه‌سازی، سرگرمی و دورهمی یا سایر. برگزارکننده هنگام ساخت یا ویرایش دسته را انتخاب می‌کند؛ فهرست عمومی با `?category=SPORTS` و کدهای مشابه قابل فیلتر است.
- هر کاربر نقش `PARTICIPANT` یا `ORGANIZER` دارد. برگزارکننده فقط رویدادهای خودش را مدیریت می‌کند.
- مجوز برگزارکنندگی با `is_organizer` از نقش شرکت‌کننده جداست؛ مدیر می‌تواند هر دو را برای یک حساب فعال نگه دارد.
- وضعیت رویداد فقط از مسیر `DRAFT → PUBLISHED → CLOSED → FINISHED` تغییر می‌کند.
- بازهٔ زمانی رویداد بعد از انتشار ثابت است؛ مرحله‌ها باید در بازهٔ رویداد باشند و ترتیب هر مرحله در همان رویداد یکتا است. نقش سخنران، داور و مربی به‌صورت متن ساده ذخیره می‌شود.
- ویژگی‌ها با مدل‌های `Attribute` و `EventAttributeValue` ذخیره می‌شوند. برای مقدارهای متنی، عددی، بولی و تاریخ ستون جداگانه داریم؛ `JSONField` استفاده نشده است.
- تعریف ویژگی‌ها در کل سامانه قابل استفادهٔ مجدد است؛ فقط برگزارکننده‌ها می‌توانند تعریف بسازند و تغییر نوع تعریفِ استفاده‌شده از پنل مدیریت هم رد می‌شود.
- نتیجه هر شرکت‌کننده یک ردیف تایپ‌شده با رتبه، امتیاز و یادداشت است.

## API

راهنمای قابل‌دسترسی از هدر سایت در مسیر `/api-docs/` قرار دارد. فرم رویداد تاریخ شمسی و ساعت را با قالب `۱۴۰۵/۰۹/۲۸ ۱۴:۳۰` می‌گیرد و هنگام ارسال به ISO تبدیل می‌کند؛ در درخواست مستقیم API، `start_at` و `end_at` را با تاریخ و ساعت کامل (برای نمونه `2027-05-20T09:00:00+03:30`) بفرستید و پایان را بعد از شروع قرار دهید.

Lists return 20 items per page. Use `?page=2` to request the next page; paginated responses include `count`, `next`, `previous` and `results`.

همه مسیرها زیر `/api/v1/` هستند. ورود با توکن DRF انجام می‌شود. پس از ورود، هدر را به شکل `Authorization: Token <token>` بفرستید.

| Method | Path | دسترسی | کاربرد |
|---|---|---|---|
| POST | `/auth/register/` | عمومی | ساخت حساب با `email`, `password`, `name` و `role` (`PARTICIPANT` یا `ORGANIZER`؛ پیش‌فرض شرکت‌کننده)؛ هر ایمیل حداکثر یک حساب از هر نوع دارد |
| GET | `/health/` | عمومی | بررسی پاسخ‌گویی API |
| POST | `/auth/login/` | عمومی | ورود و دریافت token با `email`, `password` و `role`؛ اگر ایمیل چند حساب دارد، نوع حساب الزامی است |
| GET | `/auth/me/` | کاربر واردشده | اطلاعات حساب فعلی |
| GET | `/events/` | عمومی | فهرست رویدادهای منتشرشده؛ جست‌وجو در عنوان و توضیحات با `?search=`؛ اطلاعات عمومی برگزارکننده فقط شناسه و نام است |
| GET | `/events/{id}/` | عمومی | جزئیات رویداد منتشرشده، مراحل و ویژگی‌ها؛ بدون ایمیل برگزارکننده |
| GET | `/events/{id}/results/` | عمومی | نتایج رویداد پایان‌یافته |
| POST | `/events/{id}/register/` | شرکت‌کننده | ثبت‌نام در رویداد |
| GET | `/registrations/` | شرکت‌کننده | ثبت‌نام‌های خود |
| DELETE | `/registrations/{id}/` | شرکت‌کننده | لغو ثبت‌نام خود |
| POST | `/events/{id}/feedback/` | شرکت‌کننده | بازخورد پس از پایان رویداد |
| GET | `/events/{id}/feedback/` | شرکت‌کننده | مشاهدهٔ بازخورد خود |
| GET/POST | `/organizer/events/` | برگزارکننده | فهرست رویدادهای خود / ساخت رویداد پیش‌نویس |
| GET/PATCH/DELETE | `/organizer/events/{id}/` | مالک رویداد | مدیریت رویداد |
| POST | `/organizer/events/{id}/transition/` | مالک رویداد | تغییر وضعیت با بدنهٔ `{"to":"PUBLISHED"}` |
| GET/POST | `/organizer/events/{id}/stages/` | مالک رویداد | مشاهده / ساخت مرحله |
| GET/PATCH/PUT/DELETE | `/organizer/events/{id}/stages/{stage_id}/` | مالک رویداد | مدیریت یک مرحله |
| GET/POST | `/organizer/attributes/` | برگزارکننده | تعریف ویژگی قابل استفادهٔ مجدد |
| GET/POST | `/organizer/events/{id}/attributes/` | مالک رویداد | مشاهده / افزودن مقدار ویژگی |
| GET/PATCH/PUT/DELETE | `/organizer/events/{id}/attributes/{value_id}/` | مالک رویداد | مدیریت مقدار ویژگی |
| GET | `/organizer/events/{id}/participants/` | مالک رویداد | فهرست شرکت‌کنندگان ثبت‌نام‌شده |
| GET | `/organizer/events/{id}/feedback/` | مالک رویداد | بازخوردهای رویداد |
| POST | `/organizer/events/{id}/results/` | مالک رویداد | انتشار یا ویرایش نتیجه پس از پایان رویداد |

برای مقدار ویژگی، ابتدا ویژگی را بسازید و شناسه‌اش را در `attribute` بفرستید. نمونه: `{"attribute": 1, "value": true}`. نوع `value` باید با نوع ویژگی یکسان باشد.

### نمونهٔ درخواست‌ها

برای ساخت حساب شرکت‌کننده، نقش را مشخص کنید:

```bash
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"email":"member@example.com","name":"Member","password":"Safe-Password-123!","role":"PARTICIPANT"}'
```

برای همان ایمیل می‌توانید حساب برگزارکنندهٔ جداگانه بسازید:

```bash
curl -X POST http://localhost:8000/api/v1/auth/register/ \
  -H "Content-Type: application/json" \
  -d '{"email":"member@example.com","name":"Member Host","password":"Another-Password-456!","role":"ORGANIZER"}'
```

ورود باید نوع حساب را هم مشخص کند؛ سپس در درخواست‌های محافظت‌شده از token همان حساب استفاده کنید:

```bash
curl -X POST http://localhost:8000/api/v1/auth/login/ \
  -H "Content-Type: application/json" \
  -d '{"email":"member@example.com","password":"Safe-Password-123!","role":"PARTICIPANT"}'
```

پس از ورود با حساب `ORGANIZER`، برگزارکننده می‌تواند پیش‌نویس بسازد و آن را منتشر کند:

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"title":"Design workshop","description":"A practical workshop","start_at":"2027-06-20T09:00:00Z","end_at":"2027-06-20T12:00:00Z","capacity":30}'

curl -X POST http://localhost:8000/api/v1/organizer/events/1/transition/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"to":"PUBLISHED"}'
```

برای رویداد چندمرحله‌ای، مرحله‌ها زمان و ترتیب مستقل دارند. تعریف ویژگی در کل سامانه قابل استفادهٔ مجدد است و مقدار آن برای هر رویداد جدا ذخیره می‌شود:

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/1/stages/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"order":1,"title":"Opening","start_at":"2027-06-20T09:00:00Z","end_at":"2027-06-20T10:00:00Z","speaker":"Alex"}'

curl -X POST http://localhost:8000/api/v1/organizer/attributes/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"name":"Platform","slug":"platform","value_type":"STRING"}'

curl -X POST http://localhost:8000/api/v1/organizer/events/1/attributes/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"attribute":1,"value":"online"}'
```

یک شرکت‌کننده می‌تواند در رویداد منتشرشده ثبت‌نام کند؛ پس از پایان رویداد، بازخورد بفرستد:

```bash
curl -X POST http://localhost:8000/api/v1/events/1/register/ \
  -H "Authorization: Token <token>"

curl -X POST http://localhost:8000/api/v1/events/1/feedback/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"rating":5,"comment":"Great event"}'
```

پس از تغییر وضعیت رویداد به `FINISHED`، برگزارکننده برای یک شرکت‌کنندهٔ ثبت‌نام‌شده نتیجه منتشر می‌کند:

```bash
curl -X POST http://localhost:8000/api/v1/organizer/events/1/results/ \
  -H "Authorization: Token <token>" -H "Content-Type: application/json" \
  -d '{"participant":2,"rank":1,"score":"98.50","note":"Winner"}'
```

## ساختار

مدل‌ها برای ساده‌ماندن در اپ `core` هستند. فایل‌های API طبق کاربرد در `core/api/` جدا شده‌اند: `auth.py`, `events.py`, `registrations.py` و `organizer.py`. مسیرها در `core/api/urls.py` قرار دارند و از `config/urls.py` اضافه می‌شوند.

### تصمیم ثبت‌نام در رویدادهای چندمرحله‌ای

در این پروژه ثبت‌نام برای **کل رویداد** انجام می‌شود و شرکت‌کننده با یک ثبت‌نام به همهٔ مرحله‌های همان رویداد دسترسی دارد. برای هر مرحله ثبت‌نام جداگانه وجود ندارد. ظرفیت نیز در سطح کل رویداد محاسبه و به‌صورت تراکنشی کنترل می‌شود؛ مرحله‌ها فقط زمان‌بندی، ترتیب و اطلاعات اجرایی مستقل دارند.
