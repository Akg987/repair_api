# repair_api

یه API کوچیک با Django و DRF برای ثبت درخواست تعمیر. مشتری درخواست ثبت میکنه، پشتیبانی وضعیتش رو عوض می‌کنه.

برای ساده‌سازی لاگین نداریم؛ نقش کاربر با هدر مشخص میشه:
- مشتری: `X-User-Type: customer` و `X-Customer-Id: <id مشتری>`
- پشتیبانی: `X-User-Type: support`

## اجرا

```bash
pip install -r requirements.txt
python manage.py migrate
python seed.py          
python manage.py runserver
```

بعد برو به http://127.0.0.1:8000/

## تست

```bash
python manage.py test repairs
```

تست‌ 

Uploading Rec 0022.mp4…

ها رو خودم اجرا کردم: **۷ تست، همه OK**  (شماره نامعتبر، ندیدن درخواست بقیه، تغییر وضعیت توسط مشتری، تکراری نبودن `client_request_id`، بستن بدون note، تغییر وضعیت غیرمجاز، و ذخیره شدن تاریخچه)

## چند تا نمونه curl

ثبت مشتری (شماره باید ۱۱ رقمی و با 09 شروع بشه):
```bash
curl -X POST http://127.0.0.1:8000/api/customers/ -H "Content-Type: application/json" \
  -d '{"name":"علی","phone":"09123456789"}'
```

ثبت درخواست تعمیر (اگه `client_request_id` تکراری باشه رکورد قبلی با 200 برمی‌گرده):
```bash
curl -X POST http://127.0.0.1:8000/api/repair-requests/ -H "Content-Type: application/json" \
  -H "X-User-Type: customer" -H "X-Customer-Id: 1" \
  -d '{"customer":1,"device_type":"mobile","description":"روشن نمی‌شود","client_request_id":"req-1"}'
```

دیدن درخواست‌ ها (پشتیبانی همه رو میبینه، مشتری فقط خودش رو؛ صفحه‌ بندی ۵ تایی، قدیمی‌ ترین اول):
```bash
curl http://127.0.0.1:8000/api/repair-requests/?open=true -H "X-User-Type: support"
curl "http://127.0.0.1:8000/api/repair-requests/?overdue=true" -H "X-User-Type: support"
curl "http://127.0.0.1:8000/api/repair-requests/?status=new" -H "X-User-Type: support"
```

تغییر وضعیت (فقط پشتیبانی؛ بستن بدون `note` رد می‌شه و هر تغییر توی `StatusHistory` ذخیره میشه):
```bash
curl -X PATCH http://127.0.0.1:8000/api/repair-requests/1/status/ -H "Content-Type: application/json" \
  -H "X-User-Type: support" -d '{"new_status":"reviewing","note":"در حال بررسی"}'
```

## ساختار

```
config/        تنظیمات جنگو
repairs/       مدل‌ها، ویوها، سریالایزر و تست‌ها
seed.py        ساخت داده ساختگی اولیه
db.sqlite3     دیتابیس SQLite
```
