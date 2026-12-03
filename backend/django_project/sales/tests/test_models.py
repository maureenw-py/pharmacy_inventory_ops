from datetime import datetime, timedelta, timezone as dt_timezone
from decimal import Decimal

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from inventory.models import Batch, Product
from sales.models import Sale, SaleItem

User = get_user_model()


def make_user(email="requester@gmail.com"):
    return User.objects.create_user(
        email=email, name="Requester", password="!SuperStrong1234"
    )


def make_product(name="Paracetamol", strength="500mg", tracks_expiry=True):
    return Product.objects.create(
        name=name,
        strength=strength,
        price=Decimal("5.00"),
        tracks_expiry=tracks_expiry,
    )


def make_batch(product, **overrides):
    fields = {
        "product": product,
        "initial_qty": 100,
        "total_cost": Decimal("1000.00"),
        "expiry_date": timezone.localdate() + timedelta(days=365),
    }
    fields.update(overrides)
    return Batch.objects.create(**fields)


def make_item(sale, batch, **overrides):
    fields = {
        "sale": sale,
        "batch": batch,
        "unit_price": Decimal("10.00"),
        "qty_sold": 1,
    }
    fields.update(overrides)
    return SaleItem.objects.create(**fields)


class SaleReceiptAndDefaultsTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()

    def test_existing_receipt_number_is_not_overwritten_on_save(self):
        sale = Sale.objects.create(sold_by=self.user, receipt_number="RCP-CUSTOM")
        sale.save()
        sale.refresh_from_db()
        self.assertEqual(sale.receipt_number, "RCP-CUSTOM")

    def test_receipt_number_is_generated_on_save_when_missing(self):
        sale = Sale.objects.create(sold_by=self.user)
        sale.refresh_from_db()
        self.assertIsNotNone(sale.receipt_number)

    def test_generated_receipt_number_format_and_pk(self):
        sale = Sale.objects.create(sold_by=self.user)
        sale.refresh_from_db()
        self.assertRegex(sale.receipt_number, r"^RCP-\d{6}$")
        self.assertEqual(sale.receipt_number, f"RCP-{sale.pk:06d}")

    def test_str_returns_receipt_number_and_datetime_sold(self):
        sale = Sale.objects.create(
            sold_by=self.user,
            datetime_sold=datetime(2026, 1, 15, 14, 30, tzinfo=dt_timezone.utc),
        )
        self.assertEqual(str(sale), f"{sale.receipt_number} (2026-01-15 14:30)")

    def test_defaults(self):
        sale = Sale.objects.create(sold_by=self.user)
        self.assertAlmostEqual(
            sale.datetime_sold, timezone.now(), delta=timedelta(seconds=5)
        )
        self.assertFalse(sale.is_void)


class SaleTotalTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.product = make_product()
        cls.batch = make_batch(cls.product)
        cls.sale = Sale.objects.create(sold_by=cls.user)

    def test_total_for_single_item_is_correct_and_two_decimal_places(self):
        make_item(
            self.sale, self.batch, qty_sold=3, unit_price=Decimal("10.50"),
            unit_cost=Decimal("5.00"),
        )
        total = self.sale.total
        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("31.50"))
        self.assertEqual(total.as_tuple().exponent, -2)

    def test_total_sums_multiple_items(self):
        make_item(
            self.sale, self.batch, qty_sold=2, unit_price=Decimal("10.00"),
            unit_cost=Decimal("5.00"),
        )
        make_item(
            self.sale, self.batch, qty_sold=4, unit_price=Decimal("2.50"),
            unit_cost=Decimal("1.00"),
        )
        self.assertEqual(self.sale.total, Decimal("30.00"))

    def test_total_is_zero_when_sale_has_no_items(self):
        total = self.sale.total
        self.assertIsInstance(total, Decimal)
        self.assertEqual(total, Decimal("0.00"))
        self.assertEqual(total.as_tuple().exponent, -2)


class SaleDeletionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.sale = Sale.objects.create(sold_by=cls.user)

    def test_deleting_user_with_sales_raises_protected_error(self):
        with self.assertRaises(ProtectedError):
            self.user.delete()
        self.assertTrue(User.objects.filter(pk=self.user.pk).exists())
        self.assertTrue(Sale.objects.filter(pk=self.sale.pk).exists())

    def test_deleting_sale_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            self.sale.delete()
        self.assertTrue(Sale.objects.filter(pk=self.sale.pk).exists())


class SaleItemRestrictionTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.product = make_product()
        cls.batch = make_batch(cls.product)
        cls.sale = Sale.objects.create(sold_by=cls.user)
        cls.item = make_item(cls.sale, cls.batch, qty_sold=2)

    def test_deleting_parent_sale_raises_protected_error(self):
        with self.assertRaises(ProtectedError):
            Sale.objects.filter(pk=self.sale.pk).delete()
        self.assertTrue(Sale.objects.filter(pk=self.sale.pk).exists())
        self.assertTrue(SaleItem.objects.filter(pk=self.item.pk).exists())

    def test_deleting_parent_batch_raises_protected_error(self):
        with self.assertRaises(ProtectedError):
            self.batch.delete()
        self.assertTrue(Batch.objects.filter(pk=self.batch.pk).exists())
        self.assertTrue(SaleItem.objects.filter(pk=self.item.pk).exists())

    def test_editing_existing_item_raises_validation_error(self):
        self.item.qty_sold = 5
        with self.assertRaises(ValidationError):
            self.item.save()
        self.item.refresh_from_db()
        self.assertEqual(self.item.qty_sold, 2)

    def test_deleting_item_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            self.item.delete()
        self.assertTrue(SaleItem.objects.filter(pk=self.item.pk).exists())


class SaleItemStockAndExpiryTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.sale = Sale.objects.create(sold_by=cls.user)
        cls.product = make_product()
        cls.no_expiry_product = make_product(
            name="Bandage", strength="", tracks_expiry=False
        )
        cls.batch = make_batch(cls.product)
        cls.expired_batch = make_batch(
            cls.product, expiry_date=timezone.localdate() - timedelta(days=1)
        )
        cls.expiring_today_batch = make_batch(
            cls.product, expiry_date=timezone.localdate()
        )
        cls.no_expiry_batch = make_batch(cls.no_expiry_product, expiry_date=None)

    def test_expired_batch_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            make_item(self.sale, self.expired_batch, unit_cost=Decimal("5.00"))

    def test_batch_expiring_today_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            make_item(self.sale, self.expiring_today_batch, unit_cost=Decimal("5.00"))

    def test_batch_with_null_expiry_date_succeeds(self):
        item = make_item(self.sale, self.no_expiry_batch, unit_cost=Decimal("5.00"))
        self.assertTrue(SaleItem.objects.filter(pk=item.pk).exists())

    def test_quantity_above_current_qty_raises_validation_error(self):
        with self.assertRaises(ValidationError):
            make_item(
                self.sale, self.batch, qty_sold=self.batch.current_qty + 1,
                unit_cost=Decimal("5.00"),
            )

    def test_quantity_equal_to_current_qty_succeeds(self):
        item = make_item(
            self.sale, self.batch, qty_sold=self.batch.current_qty,
            unit_cost=Decimal("5.00"),
        )
        self.assertTrue(SaleItem.objects.filter(pk=item.pk).exists())
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.current_qty, 0)

    def test_batch_quantity_unchanged_when_validation_fails(self):
        cases = {
            "expired": (self.expired_batch, 1),
            "insufficient_stock": (self.batch, self.batch.current_qty + 1),
        }
        for label, (batch, qty) in cases.items():
            with self.subTest(case=label):
                original_qty = batch.current_qty
                with self.assertRaises(ValidationError):
                    make_item(
                        self.sale, batch, qty_sold=qty, unit_cost=Decimal("5.00")
                    )
                batch.refresh_from_db()
                self.assertEqual(batch.current_qty, original_qty)

    def test_saving_item_reduces_batch_current_qty(self):
        make_item(self.sale, self.batch, qty_sold=7, unit_cost=Decimal("5.00"))
        self.batch.refresh_from_db()
        self.assertEqual(self.batch.current_qty, 93)


class SaleItemFieldTests(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.user = make_user()
        cls.sale = Sale.objects.create(sold_by=cls.user)
        cls.product = make_product()
        cls.batch = make_batch(cls.product)

    def test_full_name_returns_expected_string(self):
        item = make_item(
            self.sale, self.batch, qty_sold=3, product_name="Paracetamol 500mg",
            unit_cost=Decimal("5.00"),
        )
        self.assertEqual(item.full_name, f"3 x Paracetamol 500mg ({self.batch})")

    def test_str_returns_full_name(self):
        item = make_item(
            self.sale, self.batch, qty_sold=3, product_name="Paracetamol 500mg",
            unit_cost=Decimal("5.00"),
        )
        self.assertEqual(str(item), item.full_name)

    def test_missing_product_name_defaults_to_batch_product_name(self):
        item = make_item(self.sale, self.batch, unit_cost=Decimal("5.00"))
        self.assertEqual(item.product_name, str(self.batch.product))

    def test_null_unit_cost_defaults_to_batch_cost_per_unit(self):
        batch = make_batch(
            self.product, initial_qty=3, total_cost=Decimal("100.00")
        )
        item = make_item(self.sale, batch)
        item.refresh_from_db()
        self.assertEqual(item.unit_cost, Decimal("33.33"))
        self.assertEqual(item.unit_cost.as_tuple().exponent, -2)

    def test_provided_product_name_and_unit_cost_are_not_overwritten(self):
        item = make_item(
            self.sale, self.batch, product_name="Custom Name",
            unit_cost=Decimal("7.77"),
        )
        item.refresh_from_db()
        self.assertEqual(item.product_name, "Custom Name")
        self.assertEqual(item.unit_cost, Decimal("7.77"))