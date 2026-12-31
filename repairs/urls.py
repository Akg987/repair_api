from django.urls import path, include
from rest_framework.routers import DefaultRouter
from .views import CustomerViewSet, RepairRequestViewSet

router = DefaultRouter()
router.register("customers", CustomerViewSet)
router.register("repair-requests", RepairRequestViewSet, basename="repair-request")

urlpatterns = [path("", include(router.urls))]
