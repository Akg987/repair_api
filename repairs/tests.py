from django.test import TestCase
from rest_framework.test import APIClient
from .models import Customer, RepairRequest

class RepairApiTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.c1 = Customer.objects.create(name="علی", phone="09123456789")
        self.c2 = Customer.objects.create(name="رضا", phone="09198765432")
        self.r1 = RepairRequest.objects.create(
            customer=self.c1, device_type="mobile", description="روشن نمی‌شود",
            client_request_id="req-1")

    def test_invalid_phone_rejected(self):
        res = self.client.post("/api/customers/", {"name": "مریم", "phone": "123"}, format="json")
        self.assertEqual(res.status_code, 400)
        self.assertIn("phone", res.data)

    def test_customer_cannot_see_others_request(self):
        res = self.client.get(f"/api/repair-requests/{self.r1.id}/",
                              HTTP_X_USER_TYPE="customer", HTTP_X_CUSTOMER_ID=str(self.c2.id))
        self.assertEqual(res.status_code, 403)
                                                           
        res = self.client.get("/api/repair-requests/",
                              HTTP_X_USER_TYPE="customer", HTTP_X_CUSTOMER_ID=str(self.c2.id))
        self.assertEqual(res.data["count"], 0)

    def test_customer_cannot_change_status(self):
        res = self.client.patch(f"/api/repair-requests/{self.r1.id}/status/",
                                {"new_status": "reviewing"}, format="json",
                                HTTP_X_USER_TYPE="customer", HTTP_X_CUSTOMER_ID=str(self.c1.id))
        self.assertEqual(res.status_code, 403)

    def test_duplicate_client_request_id_not_created(self):
        data = {"customer": self.c1.id, "device_type": "mobile",
                "description": "روشن نمی‌شود", "client_request_id": "req-1"}
        res = self.client.post("/api/repair-requests/", data, format="json",
                               HTTP_X_USER_TYPE="customer", HTTP_X_CUSTOMER_ID=str(self.c1.id))
        self.assertEqual(res.status_code, 200)
        self.assertEqual(res.data["id"], self.r1.id)
        self.assertEqual(RepairRequest.objects.count(), 1)

    def test_close_without_note_rejected(self):
        res = self.client.patch(f"/api/repair-requests/{self.r1.id}/status/",
                                {"new_status": "closed"}, format="json",
                                HTTP_X_USER_TYPE="support")
        self.assertEqual(res.status_code, 400)

    def test_invalid_transition_rejected(self):
        self.r1.status = "closed"
        self.r1.save()
        res = self.client.patch(f"/api/repair-requests/{self.r1.id}/status/",
                                {"new_status": "new", "note": "برگردون"}, format="json",
                                HTTP_X_USER_TYPE="support")
        self.assertEqual(res.status_code, 400)

    def test_support_can_change_status_and_history_saved(self):
        res = self.client.patch(f"/api/repair-requests/{self.r1.id}/status/",
                                {"new_status": "reviewing", "note": "بررسی شد"}, format="json",
                                HTTP_X_USER_TYPE="support")
        self.assertEqual(res.status_code, 200)
        self.assertEqual(self.r1.history.count(), 1)
