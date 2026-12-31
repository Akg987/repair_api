from datetime import timedelta
from django.db import IntegrityError, transaction
from django.utils import timezone
from rest_framework import viewsets, status
from rest_framework.decorators import action
from rest_framework.pagination import PageNumberPagination
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework.views import APIView
from .models import Customer, RepairRequest, StatusHistory
from .serializers import CustomerSerializer, RepairRequestSerializer, ChangeStatusSerializer


ALLOWED = {
    "new": ["reviewing", "closed"],
    "reviewing": ["closed"],
    "closed": [],
}


def get_user_type(request):
    return (request.headers.get("X-User-Type") or "customer").lower()


def my_customer_id(request):
    v = request.headers.get("X-Customer-Id")
    return int(v) if v and v.isdigit() else None


class SmallPagination(PageNumberPagination):
    page_size = 5


class CustomerViewSet(viewsets.ModelViewSet):
    queryset = Customer.objects.all().order_by("id")
    serializer_class = CustomerSerializer
    permission_classes = [AllowAny]


class RepairRequestViewSet(viewsets.ModelViewSet):
    serializer_class = RepairRequestSerializer
    permission_classes = [AllowAny]
    pagination_class = SmallPagination

    def get_queryset(self):
        qs = RepairRequest.objects.select_related("customer").all()
        user_type = get_user_type(self.request)

        if user_type == "customer":
            cid = my_customer_id(self.request)
            qs = qs.filter(customer_id=cid) if cid else qs.none()

        st = self.request.query_params.get("status")
        if st:
            qs = qs.filter(status=st)

        if self.request.query_params.get("open") == "true":
            qs = qs.exclude(status="closed")

        if self.request.query_params.get("overdue") == "true":
            cutoff = timezone.now() - timedelta(hours=48)
            qs = qs.exclude(status="closed").filter(created_at__lt=cutoff)

        return qs.order_by("created_at") 

    def create(self, request, *args, **kwargs):
        serializer = self.get_serializer(data=request.data)
        serializer.is_valid(raise_exception=True)
        cid_req = serializer.validated_data["client_request_id"]

        if get_user_type(request) == "customer":
            cid = my_customer_id(request)
            if cid is not None and serializer.validated_data["customer"].id != cid:
                return Response({"detail": "شما فقط می‌توانید برای خودتان درخواست ثبت کنید"},
                                status=status.HTTP_403_FORBIDDEN)

        existing = RepairRequest.objects.filter(client_request_id=cid_req).first()
        if existing:
            return Response(self.get_serializer(existing).data, status=status.HTTP_200_OK)

        try:
            with transaction.atomic():
                obj = serializer.save()
        except IntegrityError:  
            existing = RepairRequest.objects.get(client_request_id=cid_req)
            return Response(self.get_serializer(existing).data, status=status.HTTP_200_OK)

        return Response(self.get_serializer(obj).data, status=status.HTTP_201_CREATED)

    def retrieve(self, request, *args, **kwargs):
        obj = RepairRequest.objects.filter(pk=kwargs.get("pk")).first()
        if obj is None:
            return Response({"detail": "پیدا نشد"}, status=status.HTTP_404_NOT_FOUND)
        if get_user_type(request) == "customer" and obj.customer_id != my_customer_id(request):
            return Response({"detail": "دسترسی غیرمجاز"}, status=status.HTTP_403_FORBIDDEN)
        return Response(self.get_serializer(obj).data)

    def update(self, request, *args, **kwargs):
        obj = RepairRequest.objects.filter(pk=kwargs.get("pk")).first()
        if obj is None:
            return Response({"detail": "پیدا نشد"}, status=status.HTTP_404_NOT_FOUND)
        if get_user_type(request) == "customer" and obj.customer_id != my_customer_id(request):
            return Response({"detail": "دسترسی غیرمجاز"}, status=status.HTTP_403_FORBIDDEN)
        self.instance = obj
        serializer = self.get_serializer(obj, data=request.data, partial=True)
        serializer.is_valid(raise_exception=True)
        serializer.save()
        return Response(serializer.data)

    partial_update = update

    @action(detail=True, methods=["patch"], url_path="status")
    def change_status(self, request, pk=None):
        if get_user_type(request) != "support":
            return Response({"detail": "فقط پشتیبانی می‌تواند وضعیت را تغییر دهد"},
                            status=status.HTTP_403_FORBIDDEN)
        obj = self.get_object()
        ser = ChangeStatusSerializer(data=request.data)
        ser.is_valid(raise_exception=True)
        new_status = ser.validated_data["new_status"]
        note = ser.validated_data.get("note", "")

        if new_status not in ALLOWED.get(obj.status, []):
            return Response({"detail": f"تغییر وضعیت از {obj.status} به {new_status} مجاز نیست"},
                            status=status.HTTP_400_BAD_REQUEST)
        if new_status == "closed" and not note.strip():
            return Response({"detail": "برای بستن درخواست، note لازم است"},
                            status=status.HTTP_400_BAD_REQUEST)

        old = obj.status
        obj.status = new_status
        obj.save()
        StatusHistory.objects.create(
            repair_request=obj, old_status=old, new_status=new_status,
            note=note, changed_by="support",
        )
        return Response(self.get_serializer(obj).data)
