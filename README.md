# Event Planet

یک API ساده برای مدیریت رویدادها با Django REST Framework، PostgreSQL و Docker. رابط کاربری جداگانه لازم نیست.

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

پنل مدیریت در `/admin/` قرار دارد. مقدارهای `.env`: `SECRET_KEY`, `DEBUG`, `ALLOWED_HOSTS`, `DB_NAME`, `DB_USER`, `DB_PASSWORD`, `DB_HOST` و `DB_PORT` هستند. اطلاعات پایگاه داده را برای محیط واقعی عوض کنید.

ثبت‌نام عمومی فقط حساب `PARTICIPANT` می‌سازد و ارسال فیلد `role` با خطای اعتبارسنجی رد می‌شود. برای اعطای دسترسی برگزارکننده، مدیر می‌تواند در پنل `/admin/` گزینهٔ `is_organizer` را برای همان حساب فعال کند و نقش `PARTICIPANT` را نگه دارد؛ بنابراین یک حساب با همان ایمیل هم در رویدادها شرکت می‌کند و هم رویداد می‌سازد. `createsuperuser` یک حساب مدیر با دسترسی برگزارکننده می‌سازد.

## تصمیم‌های طراحی

- ثبت‌نام برای کل رویداد است و هر شرکت‌کننده برای هر رویداد حداکثر یک ثبت‌نام فعال دارد؛ پس از لغو، تا وقتی رویداد `PUBLISHED` است امکان ثبت‌نام دوباره وجود دارد و زمان ثبت‌نام تازه می‌شود. لغو حتی پس از بسته‌شدن یا پایان رویداد مجاز است.
- ظرفیت در سطح رویداد نگهداری و هنگام ثبت‌نام با قفل تراکنشی بررسی می‌شود.
- هر کاربر نقش `PARTICIPANT` یا `ORGANIZER` دارد. برگزارکننده فقط رویدادهای خودش را مدیریت می‌کند.
- وضعیت رویداد فقط از مسیر `DRAFT → PUBLISHED → CLOSED → FINISHED` تغییر می‌کند.
- ویژگی‌ها با مدل‌های `Attribute` و `EventAttributeValue` ذخیره می‌شوند. برای مقدارهای متنی، عددی، بولی و تاریخ ستون جداگانه داریم؛ `JSONField` استفاده نشده است.
- تعریف ویژگی‌ها در کل سامانه قابل استفادهٔ مجدد است؛ فقط برگزارکننده‌ها می‌توانند تعریف بسازند و تغییر نوع تعریفِ استفاده‌شده از پنل مدیریت هم رد می‌شود.
- نتیجه هر شرکت‌کننده یک ردیف تایپ‌شده با رتبه، امتیاز و یادداشت است.

## API

Lists return 20 items per page. Use `?page=2` to request the next page; paginated responses include `count`, `next`, `previous` and `results`.

همه مسیرها زیر `/api/v1/` هستند. ورود با توکن DRF انجام می‌شود. پس از ورود، هدر را به شکل `Authorization: Token <token>` بفرستید.

| Method | Path | دسترسی | کاربرد |
|---|---|---|---|
| POST | `/auth/register/` | عمومی | ساخت حساب شرکت‌کننده با `email`, `password`, `name`؛ رمز با سیاست Django بررسی می‌شود؛ نقش ورودی پذیرفته نمی‌شود |
| GET | `/health/` | عمومی | بررسی پاسخ‌گویی API |
| POST | `/auth/login/` | عمومی | ورود و دریافت token با `username` (ایمیل) و `password` |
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

## ساختار

مدل‌ها برای ساده‌ماندن در اپ `core` هستند. فایل‌های API طبق کاربرد در `core/api/` جدا شده‌اند: `auth.py`, `events.py`, `registrations.py` و `organizer.py`. مسیرها در `core/api/urls.py` قرار دارند و از `config/urls.py` اضافه می‌شوند.
