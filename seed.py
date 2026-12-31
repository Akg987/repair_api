import os, django
os.environ.setdefault("DJANGO_SETTINGS_MODULE", "config.settings")
django.setup()
from repairs.models import Customer, RepairRequest

Customer.objects.get_or_create(name="علی محمدی", phone="09123456789",
                               defaults={"address_line": "تهران، خیابان ولیعصر"})
c2, _ = Customer.objects.get_or_create(name="رضا کریمی", phone="09198765432")
c1 = Customer.objects.get(name="علی محمدی")
RepairRequest.objects.get_or_create(
    customer=c1, device_type="mobile", description="گوشی روشن نمی‌شود",
    client_request_id="seed-1")
print("seed انجام شد:", Customer.objects.count(), "مشتری،", RepairRequest.objects.count(), "درخواست")
