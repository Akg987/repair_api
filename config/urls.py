from django.contrib import admin
from django.http import HttpResponse, JsonResponse, HttpResponseRedirect
from django.urls import path, include
from django.utils.html import escape
from django.views.decorators.http import require_POST
from django.middleware.csrf import get_token
from .jwt_auth import create_token, decode_token
import re, uuid

SUPPORT_USER, SUPPORT_PASS = "support", "123456"              
STATUS_FA = {"new": " جدید", "reviewing": " در حال بررسی", "closed": " بسته"}
CSS = """<style>body{font-family:Tahoma,Arial,sans-serif;background:#eef2f7;margin:0;color:#1f2937}
header{background:#1d4ed8;color:#fff;padding:14px 22px;display:flex;gap:16px;align-items:center;flex-wrap:wrap}
header a{color:#fff;text-decoration:none;font-weight:bold} h1{font-size:19px;margin:0}
.wrap{max-width:1000px;margin:24px auto;padding:0 16px}.card{background:#fff;border-radius:14px;padding:20px;margin-bottom:20px;box-shadow:0 2px 10px #0001}
table{width:100%;border-collapse:collapse}th,td{padding:10px;border-bottom:1px solid #e5e7eb;text-align:right}th{background:#eff6ff}
input,select,textarea{width:100%;padding:10px;margin:6px 0 14px;border:1px solid #cbd5e1;border-radius:8px;box-sizing:border-box}
button,.btn{background:#2563eb;color:#fff;border:0;padding:10px 18px;border-radius:8px;cursor:pointer;text-decoration:none;display:inline-block}
button:hover,.btn:hover{background:#1d4ed8}.badge{background:#dbeafe;color:#1e40db;padding:4px 12px;border-radius:20px;font-size:13px}
.ok{background:#dcfce7;color:#166534;padding:12px;border-radius:10px;margin-bottom:16px}.err{background:#fee2e2;color:#991b1b;padding:12px;border-radius:10px;margin-bottom:16px}
.filters{display:flex;gap:8px;flex-wrap:wrap}.filters a{background:#fff;color:#1d4ed8;padding:8px 14px;border-radius:20px;text-decoration:none;border:1px solid #bfdbfe}
small{color:#64748b}.logout{margin-right:auto;display:flex;gap:10px;align-items:center}.logout form{margin:0}.logout button{background:#fff;color:#1d4ed8}</style>"""

CSRF = "<input type=hidden name=csrfmiddlewaretoken value='__CSRF__'>"

def current_user(request):
    data = decode_token(request.COOKIES.get("jwt_token", ""))
    if not data:
        return None
    if data.get("type") == "customer":
        from repairs.models import Customer
        c = Customer.objects.filter(pk=data.get("customer_id")).first()
        if not c:
            return None
        return {"type": "customer", "customer_id": c.id, "name": c.name}
    return {"type": "support", "customer_id": None, "name": "پشتیبانی"}

def is_support(u): return u and u["type"] == "support"

def layout(request, title, body, user, msg="", err=""):
    note = f"<div class=err>{escape(err)}</div>" if err else (f"<div class=ok>{escape(msg)}</div>" if msg else "")
    if is_support(user):
        menu = "<a href='/'> خانه</a><a href='/customers/'> مشتری‌ها</a><a href='/requests/'> همه درخواست‌ها</a><a href='/requests/new/'> درخواست جدید</a>"
    else:
        menu = "<a href='/'> خانه من</a><a href='/requests/'> درخواست‌های من</a><a href='/requests/new/'> ثبت درخواست جدید</a>"
    html = f"<!doctype html><html lang=fa dir=rtl><head><meta charset=utf-8><title>{escape(title)}</title>{CSS}</head><body>"
    html += f"<header><h1> سیستم درخواست تعمیر</h1>{menu}<span class=logout> {escape(user['name'])} ({'پشتیبانی' if is_support(user) else 'مشتری'})<form method=post action='/logout/'>{CSRF}<button>خروج </button></form></span></header>"
    html += f"<div class=wrap>{note}{body}</div></body></html>"
    return HttpResponse(html.replace("__CSRF__", get_token(request)))

def guard(request):
    user = current_user(request)
    return user, (None if user else HttpResponseRedirect("/login/"))

def pop(request): return request.session.pop("msg", ""), request.session.pop("err", "")
def flash(request, msg=None, err=None):
    if msg: request.session["msg"] = msg
    if err: request.session["err"] = err

def login_view(request):
    from repairs.models import Customer
    msg, err = pop(request)
    if request.method == "POST":
        kind = request.POST.get("kind", "customer")
        resp = HttpResponseRedirect("/")
        if kind == "support":
            if request.POST.get("username", "").strip() == SUPPORT_USER and request.POST.get("password", "") == SUPPORT_PASS:
                resp.set_cookie("jwt_token", create_token("support"), httponly=True, max_age=86400)
                return resp
            err = "نام کاربری یا رمز پشتیبانی اشتباهه  (نام کاربری: support — رمز: 123456)"
        else:
            cid = request.POST.get("customer_id", "")
            if cid and Customer.objects.filter(pk=cid).exists():
                resp.set_cookie("jwt_token", create_token("customer", int(cid)), httponly=True, max_age=86400)
                return resp
            err = "اول یک مشتری انتخاب کن "
    opts = "".join(f"<option value={c.id}>{escape(c.name)} — {escape(c.phone)}</option>" for c in Customer.objects.all())
    body = f"""<div class=card style='max-width:480px;margin:40px auto'><h2> ورود</h2>
    <form method=post>{CSRF}
    <label>نوع کاربر</label><select name=kind id=kind onchange="document.getElementById('cust').style.display=this.value=='customer'?'block':'none';document.getElementById('sup').style.display=this.value=='support'?'block':'none'">
    <option value=customer> مشتری</option><option value=support> پشتیبانی</option></select>
    <div id=cust><label>خودت رو به‌عنوان مشتری انتخاب کن</label><select name=customer_id><option value=''>— انتخاب مشتری —</option>{opts}</select>
    <p><small>هنوز مشتری نیستی؟ <a href='/customers/new/'>اول ثبت‌نام کن</a> (صفحه ثبت‌نام بدون لاگین کار می‌کنه)</small></p></div>
    <div id=sup style='display:none'><label>نام کاربری پشتیبانی</label><input name=username placeholder="support"><label>رمز</label><input type=password name=password placeholder="123456"></div>
    <button type=submit style='width:100%'>ورود </button></form></div>"""
                                       
    html = f"<!doctype html><html lang=fa dir=rtl><head><meta charset=utf-8><title>ورود</title>{CSS}</head><body><header><h1> سیستم درخواست تعمیر</h1></header><div class=wrap>{'<div class=err>'+escape(err)+'</div>' if err else ''}{body}</div></body></html>"
    return HttpResponse(html.replace("__CSRF__", get_token(request)))

@require_POST
def logout_view(request):
    r = HttpResponseRedirect("/login/"); r.delete_cookie("jwt_token"); return r

def home(request):
    user, redir = guard(request)
    if redir: return redir
    from repairs.models import Customer, RepairRequest
    msg, err = pop(request)
    if is_support(user):
        stats = f" مشتری‌ها: <b>{Customer.objects.count()}</b> |  درخواست‌ها: <b>{RepairRequest.objects.count()}</b> |  جدید: <b>{RepairRequest.objects.filter(status='new').count()}</b> |  در حال بررسی: <b>{RepairRequest.objects.filter(status='reviewing').count()}</b> |  بسته: <b>{RepairRequest.objects.filter(status='closed').count()}</b>"
        actions = "<a class=btn href='/customers/new/'> مشتری جدید</a> <a class=btn href='/requests/new/'> درخواست جدید</a> <a class=btn href='/requests/'> همه درخواست‌ها</a>"
    else:
        mine = RepairRequest.objects.filter(customer_id=user["customer_id"])
        stats = f" درخواست‌های من: <b>{mine.count()}</b> |  جدید: <b>{mine.filter(status='new').count()}</b> |  در حال بررسی: <b>{mine.filter(status='reviewing').count()}</b> |  بسته: <b>{mine.filter(status='closed').count()}</b>"
        actions = "<a class=btn href='/requests/new/'> ثبت درخواست جدید</a> <a class=btn href='/requests/'> درخواست‌های من</a>"
    body = f"<div class=card><h2>سلام {escape(user['name'])} </h2><p>{stats}</p><p>{actions}</p></div>"
    return layout(request, "خانه", body, user, msg, err)

def customers(request):
    user, redir = guard(request)
    if redir: return redir
    if not is_support(user):
        flash(request, err=" فقط پشتیبانی لیست مشتری‌ها رو می‌بینه"); return HttpResponseRedirect("/")
    from repairs.models import Customer
    msg, err = pop(request)
    rows = "".join(f"<tr><td>{c.id}</td><td>{escape(c.name)}</td><td>{escape(c.phone)}</td><td>{escape(c.address_line or '—')}</td><td><a href='/requests/new/?customer={c.id}'>ثبت درخواست</a></td></tr>" for c in Customer.objects.all()) or "<tr><td colspan=5>هنوز مشتری‌ای ثبت نشده</td></tr>"
    body = f"<div class=card><h2> مشتری‌ها</h2><p><a class=btn href='/customers/new/'> مشتری جدید</a></p><table><tr><th>شناسه</th><th>نام</th><th>موبایل</th><th>آدرس</th><th>عملیات</th></tr>{rows}</table></div>"
    return layout(request, "مشتری‌ها", body, user, msg, err)

def customer_new(request):
    user = current_user(request)                               
    msg, err = pop(request)
    if request.method == "POST":
        from repairs.models import Customer
        name = request.POST.get("name", "").strip(); phone = request.POST.get("phone", "").strip(); addr = request.POST.get("address_line", "").strip()
        if not name: err = "نام الزامیه "
        elif not re.fullmatch(r"09\d{9}", phone): err = "شماره موبایل باید ۱۱ رقمی و شروع‌شونده با 09 باشد "
        else:
            c = Customer.objects.create(name=name, phone=phone, address_line=addr)
            flash(request, msg=" ثبت‌نام شد؛ حالا از صفحه ورود با همین نام وارد شو")
            if is_support(user): return HttpResponseRedirect("/customers/")
            r = HttpResponseRedirect("/login/"); r.set_cookie("jwt_token", create_token("customer", c.id), httponly=True, max_age=86400); return r
    body = f"""<div class=card style='max-width:560px;margin:auto'><h2> ثبت مشتری جدید</h2><form method=post>{CSRF}
    <label>نام *</label><input name=name required><label>موبایل * (۱۱ رقم با 09)</label><input name=phone required>
    <label>آدرس (اختیاری)</label><input name=address_line><button type=submit> ثبت مشتری</button></form></div>"""
    if not user:
        html = f"<!doctype html><html lang=fa dir=rtl><head><meta charset=utf-8><title>ثبت مشتری</title>{CSS}</head><body><header><h1> سیستم درخواست تعمیر</h1><a href='/login/'>ورود</a></header><div class=wrap>{'<div class=err>'+escape(err)+'</div>' if err else ''}{body}</div></body></html>"
        return HttpResponse(html.replace("__CSRF__", get_token(request)))
    return layout(request, "مشتری جدید", body, user, msg, err)

def visible(user, qs):
    return qs if is_support(user) else qs.filter(customer_id=user["customer_id"])

def requests_list(request):
    user, redir = guard(request)
    if redir: return redir
    from repairs.models import RepairRequest
    from django.utils import timezone
    from datetime import timedelta
    msg, err = pop(request)
    qs = visible(user, RepairRequest.objects.select_related("customer").order_by("created_at"))
    f = request.GET.get("filter", "")
    if f in ("new", "reviewing", "closed"): qs = qs.filter(status=f)
    elif f == "open": qs = qs.exclude(status="closed")
    elif f == "overdue": qs = qs.exclude(status="closed").filter(created_at__lt=timezone.now()-timedelta(hours=48))
    rows = "".join(f"<tr><td>{r.id}</td><td>{escape(r.customer.name)}</td><td>{escape(r.device_type)}</td><td>{escape(r.description)}</td><td><span class=badge>{STATUS_FA.get(r.status, r.status)}</span></td><td><a class=btn href='/requests/{r.id}/'>مشاهده</a></td></tr>" for r in qs) or "<tr><td colspan=6>درخواستی پیدا نشد.</td></tr>"
    overdue_link = "<a href='/requests/?filter=overdue'>معوق (بیش از ۴۸ ساعت)</a>" if is_support(user) else ""
    body = f"""<div class=card><h2> {'همه درخواست‌ها' if is_support(user) else 'درخواست‌های من'}</h2>
    <div class=filters><a href='/requests/'>همه</a><a href='/requests/?filter=new'> جدید</a><a href='/requests/?filter=reviewing'> در حال بررسی</a><a href='/requests/?filter=closed'> بسته</a><a href='/requests/?filter=open'>بازها</a>{overdue_link}</div><br>
    <p><a class=btn href='/requests/new/'> درخواست جدید</a></p>
    <table><tr><th>شناسه</th><th>مشتری</th><th>دستگاه</th><th>شرح</th><th>وضعیت</th><th>عملیات</th></tr>{rows}</table></div>"""
    return layout(request, "درخواست‌ها", body, user, msg, err)

def request_new(request):
    user, redir = guard(request)
    if redir: return redir
    from repairs.models import Customer, RepairRequest
    msg, err = pop(request)
    if request.method == "POST":
        cid = request.POST.get("customer", ""); device = request.POST.get("device_type", "").strip(); desc = request.POST.get("description", "").strip()
        crid = request.POST.get("client_request_id", "").strip() or uuid.uuid4().hex[:12]
        if not device or not desc: err = "دستگاه و شرح مشکل الزامی‌ان "
        elif not is_support(user): cid = user["customer_id"]
        if not err:
            if RepairRequest.objects.filter(client_request_id=crid).exists():
                r = RepairRequest.objects.get(client_request_id=crid); flash(request, msg=f" این درخواست قبلاً ثبت شده بود (شماره {r.id})"); return HttpResponseRedirect(f"/requests/{r.id}/")
            r = RepairRequest.objects.create(customer_id=cid, device_type=device, description=desc, client_request_id=crid)
            flash(request, msg=" درخواست ثبت شد"); return HttpResponseRedirect(f"/requests/{r.id}/")
    if is_support(user):
        sel = request.GET.get("customer", "")
        opts = "".join(f"<option value={c.id} {'selected' if str(sel)==str(c.id) else ''}>{escape(c.name)} — {escape(c.phone)}</option>" for c in Customer.objects.all())
        cust_field = f"<label>مشتری *</label><select name=customer required><option value=''>— انتخاب مشتری —</option>{opts}</select>"
    else:
        cust_field = f"<label>مشتری</label><input value='{escape(user['name'])}' disabled><small>به‌عنوان مشتری، درخواست فقط برای خودت ثبت می‌شه.</small><br>"
    body = f"""<div class=card><h2> ثبت درخواست تعمیر جدید</h2><form method=post>{CSRF}{cust_field}
    <label>نوع دستگاه *</label><input name=device_type required placeholder="مثلاً موبایل">
    <label>شرح مشکل *</label><textarea name=description rows=4 required></textarea>
    <button type=submit> ثبت درخواست</button></form></div>"""
    return layout(request, "درخواست جدید", body, user, msg, err)

def request_detail(request, rid):
    user, redir = guard(request)
    if redir: return redir
    from repairs.models import RepairRequest
    msg, err = pop(request)
    r = visible(user, RepairRequest.objects.select_related("customer")).filter(pk=rid).first()
    if not r:
        return layout(request, "درخواست", "<div class=card><h2> پیدا نشد یا دسترسی نداری</h2><a class=btn href='/requests/'>برگشت به لیست</a></div>", user, msg, err)
    hist = "".join(f"<tr><td>{STATUS_FA.get(h.old_status, h.old_status)}</td><td>⬅</td><td>{STATUS_FA.get(h.new_status, h.new_status)}</td><td>{escape(h.note or '—')}</td></tr>" for h in r.history.all()) or "<tr><td colspan=4>هنوز تغییری ثبت نشده</td></tr>"
    status_form = ""
    if is_support(user):
        status_form = f"""<div class=card><h2> تغییر وضعیت (پشتیبانی)</h2><form method=post action='/requests/{r.id}/status/'>{CSRF}
        <label>وضعیت جدید</label><select name=new_status><option value=reviewing> در حال بررسی</option><option value=closed> بسته</option><option value=new> جدید</option></select>
        <label>توضیح (برای بستن الزامی)</label><textarea name=note rows=3></textarea><button type=submit> اعمال</button></form></div>"""
    else:
        status_form = "<div class=card><p> تو به‌عنوان مشتری فقط وضعیت درخواستت رو می‌بینی؛ تغییر وضعیت مخصوص پشتیبانیه.</p></div>"
    body = f"""<div class=card><h2> درخواست {r.id}</h2><table>
    <tr><th>مشتری</th><td>{escape(r.customer.name)}</td></tr><tr><th>دستگاه</th><td>{escape(r.device_type)}</td></tr>
    <tr><th>شرح</th><td>{escape(r.description)}</td></tr><tr><th>وضعیت</th><td><span class=badge>{STATUS_FA.get(r.status, r.status)}</span></td></tr>
    <tr><th>کد پیگیری</th><td>{escape(r.client_request_id)}</td></tr></table></div>{status_form}
    <div class=card><h2> تاریخچه</h2><table><tr><th>از</th><th></th><th>به</th><th>توضیح</th></tr>{hist}</table></div>"""
    return layout(request, f"درخواست {r.id}", body, user, msg, err)

@require_POST
def request_status(request, rid):
    user, redir = guard(request)
    if redir: return redir
    if not is_support(user):
        flash(request, err=" فقط پشتیبانی می‌تونه وضعیت رو تغییر بده"); return HttpResponseRedirect(f"/requests/{rid}/")
    from repairs.models import RepairRequest, StatusHistory
    r = RepairRequest.objects.filter(pk=rid).first()
    if not r: return HttpResponseRedirect("/requests/")
    new = request.POST.get("new_status", ""); note = request.POST.get("note", "").strip()
    allowed = {"new": ["reviewing", "closed"], "reviewing": ["closed"], "closed": []}
    if new not in allowed.get(r.status, []): flash(request, err=f" تغییر وضعیت از {STATUS_FA.get(r.status, r.status)} به {STATUS_FA.get(new, new)} مجاز نیست")
    elif new == "closed" and not note: flash(request, err=" برای بستن، توضیح الزامیه")
    else:
        old = r.status; r.status = new; r.save()
        StatusHistory.objects.create(repair_request=r, old_status=old, new_status=new, note=note, changed_by="support")
        flash(request, msg=" وضعیت تغییر کرد")
    return HttpResponseRedirect(f"/requests/{r.id}/")

urlpatterns = [
    path('', home), path('login/', login_view), path('logout/', logout_view),
    path('customers/', customers), path('customers/new/', customer_new),
    path('requests/', requests_list), path('requests/new/', request_new),
    path('requests/<int:rid>/', request_detail), path('requests/<int:rid>/status/', request_status),
    path('admin/', admin.site.urls), path('api/', include('repairs.urls')),
]
