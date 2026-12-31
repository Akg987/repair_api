import re
from rest_framework import serializers
from .models import Customer, RepairRequest, StatusHistory

def check_phone(value):
    if not re.fullmatch(r"09\d{9}", value or ""):
        raise serializers.ValidationError("شماره موبایل باید ۱۱ رقمی و شروع‌شونده با 09 باشد")
    return value

class CustomerSerializer(serializers.ModelSerializer):
    class Meta:
        model = Customer
        fields = ["id", "name", "phone", "address_line"]

    def validate_phone(self, value):
        return check_phone(value)

class RepairRequestSerializer(serializers.ModelSerializer):
    class Meta:
        model = RepairRequest
        fields = ["id", "customer", "device_type", "description", "status",
                  "client_request_id", "created_at", "updated_at"]
        read_only_fields = ["id", "status", "created_at", "updated_at"]
        extra_kwargs = {"client_request_id": {"validators": []}}                                 

class StatusHistorySerializer(serializers.ModelSerializer):
    class Meta:
        model = StatusHistory
        fields = ["id", "repair_request", "old_status", "new_status", "note", "changed_by", "changed_at"]
        read_only_fields = fields

class ChangeStatusSerializer(serializers.Serializer):
    new_status = serializers.ChoiceField(choices=["new", "reviewing", "closed"])
    note = serializers.CharField(required=False, allow_blank=True, default="")
