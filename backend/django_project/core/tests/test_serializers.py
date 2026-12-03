from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.test import TestCase
from django.utils import timezone

from inventory.models import Batch, Product
from core.serializers import (
    ChartQuerySerializer,
    ExpiredBatchSerializer,
    LowStockItemSerializer,
    LowStockResponseSerializer,
    TodayRevenueSerializer,
)


class LowStockItemSerializerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.product = Product.objects.create(
            name="paracetamol",
            strength="500 mg",
            price=Decimal("5.00"),
            reorder_threshold=20,
        )
        cls.product.total_qty = 8
        cls.product.gap = 12

        cls.no_strength_product = Product.objects.create(
            name="cotton wool",
            strength="",
            price=Decimal("2.50"),
            reorder_threshold=5,
        )
        cls.no_strength_product.total_qty = 1
        cls.no_strength_product.gap = 4

    def test_output_has_exact_keys_and_mapped_values(self):
        data = dict(LowStockItemSerializer(self.product).data)

        self.assertEqual(
            data,
            {
                "name": "Paracetamol 500mg",
                "current_quantity": 8,
                "reorder_threshold": 20,
                "gap": 12,
            },
        )

    def test_name_has_no_trailing_space_when_strength_is_empty(self):
        data = LowStockItemSerializer(self.no_strength_product).data

        self.assertEqual(data["name"], "Cotton Wool")


class LowStockResponseSerializerTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.first = Product.objects.create(
            name="amoxicillin",
            strength="250mg",
            price=Decimal("8.00"),
            reorder_threshold=15,
        )
        cls.first.total_qty = 3
        cls.first.gap = 12

        cls.second = Product.objects.create(
            name="vitamin c",
            strength="",
            price=Decimal("3.00"),
            reorder_threshold=10,
        )
        cls.second.total_qty = 0
        cls.second.gap = 10

    def test_empty_items_serializes_to_empty_list(self):
        data = dict(LowStockResponseSerializer({"items": []}).data)

        self.assertEqual(data, {"items": []})

    def test_multiple_items_keep_order_and_nested_shape(self):
        data = LowStockResponseSerializer({"items": [self.first, self.second]}).data

        self.assertEqual(
            [item["name"] for item in data["items"]],
            ["Amoxicillin 250mg", "Vitamin C"],
        )
        for item in data["items"]:
            self.assertEqual(
                set(item.keys()),
                {"name", "current_quantity", "reorder_threshold", "gap"},
            )
        self.assertEqual(data["items"][1]["current_quantity"], 0)


class ExpiredBatchSerializerTests(TestCase):
    FIXED_TODAY = date(2026, 11, 27)

    @classmethod
    def setUpTestData(cls):
        cls.product = Product.objects.create(
            name="ibuprofen",
            strength="400mg",
            price=Decimal("6.00"),
        )

    def make_batch(self, expiry_date, batch_code="B001"):
        return Batch.objects.create(
            product=self.product,
            batch_code=batch_code,
            initial_qty=50,
            current_qty=40,
            total_cost=Decimal("100.00"),
            expiry_date=expiry_date,
        )

    def test_days_left_for_future_today_and_past_expiry(self):
        cases = [
            ("FUTURE", timedelta(days=10), 10),
            ("TODAY", timedelta(days=0), 0),
            ("PAST", timedelta(days=-3), -3),
        ]
        for code, offset, expected in cases:
            with self.subTest(code=code):
                batch = self.make_batch(self.FIXED_TODAY + offset, batch_code=code)
                with patch(
                    "core.serializers.timezone.localdate",
                    return_value=self.FIXED_TODAY,
                ):
                    data = ExpiredBatchSerializer(batch).data

                self.assertEqual(data["days_left"], expected)

    def test_output_has_exact_keys_and_mapped_values(self):
        batch = self.make_batch(self.FIXED_TODAY - timedelta(days=2))

        with patch(
            "core.serializers.timezone.localdate",
            return_value=self.FIXED_TODAY,
        ):
            data = dict(ExpiredBatchSerializer(batch).data)

        self.assertEqual(
            data,
            {
                "id": batch.pk,
                "name": "Ibuprofen 400mg",
                "code": "B001",
                "current_qty": 40,
                "days_left": -2,
            },
        )


class TodayRevenueSerializerTests(TestCase):
    def setUp(self):
        self.today = date(2026, 11, 27)
        self.as_of = timezone.now()

    def serialize(self, total_revenue):
        return TodayRevenueSerializer(
            {
                "date": self.today,
                "as_of": self.as_of,
                "total_revenue": total_revenue,
            }
        ).data

    def test_total_revenue_always_has_two_decimal_places(self):
        cases = [
            (Decimal("0"), "0.00"),
            (Decimal("1500.5"), "1500.50"),
            (Decimal("1500"), "1500.00"),
        ]
        for value, expected in cases:
            with self.subTest(value=value):
                self.assertEqual(self.serialize(value)["total_revenue"], expected)

    def test_total_revenue_at_max_digits_boundary(self):
        data = self.serialize(Decimal("999999999999.99"))

        self.assertEqual(data["total_revenue"], "999999999999.99")


class ChartQuerySerializerTests(TestCase):
    def test_valid_periods_are_accepted(self):
        for period in ["daily", "weekly", "monthly"]:
            with self.subTest(period=period):
                serializer = ChartQuerySerializer(data={"period": period})

                self.assertTrue(serializer.is_valid())
                self.assertEqual(serializer.validated_data["period"], period)

    def test_invalid_periods_are_rejected(self):
        cases = [
            {"period": "yearly"},
            {"period": "Daily"},
            {"period": ""},
            {},
        ]
        for payload in cases:
            with self.subTest(payload=payload):
                serializer = ChartQuerySerializer(data=payload)

                self.assertFalse(serializer.is_valid())
                self.assertIn("period", serializer.errors)