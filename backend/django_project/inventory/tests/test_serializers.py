from datetime import date, timedelta
from types import SimpleNamespace
from unittest.mock import patch

from django.test import SimpleTestCase, TestCase
from django.utils import timezone
from rest_framework import status
from unittest.mock import MagicMock

from django.core.files.uploadedfile import SimpleUploadedFile
from rest_framework import serializers

from inventory.models import Batch, Product
from inventory.serializers import (
    BarcodeQuerySerializer,
    BatchInputSerializer,
    InventoryBatchSerializer,
    InventoryListSerializer,
    ProductConflict,
    ProductCreateSerializer,
    ProductDetailSerializer,
    BatchCreateSerializer,
    BatchDetailSerializer,
    BulkCategoryChangeSerializer,
    BulkDeleteSerializer,
    BulkProductIdsSerializer,
    ProductImageSerializer,
    ProductImportSerializer,
    ProductUpdateSerializer,
    build_import_payload,
    validate_expiry_date,
    BULK_MAX_IDS,
    PHARMA_CATEGORIES,
    calculate_nearest_expiry,
    calculate_total_stock,
    normalize_barcode,
    normalize_name,
    normalize_sku,
    normalize_strength,
)

TODAY = date(2026, 6, 15)


def stub_batch(**kwargs):
    defaults = {
        "batch_code": "B1",
        "current_qty": 5,
        "expiry_date": None,
        "expiring_soon": False,
    }
    defaults.update(kwargs)
    return SimpleNamespace(**defaults)


def make_product(**kwargs):
    defaults = {
        "name": "Paracetamol",
        "strength": "500mg",
        "price": "100.00",
        "category": Product.Category.OTC,
    }
    defaults.update(kwargs)
    return Product.objects.create(**defaults)

PHARMA_CATEGORY = next(iter(PHARMA_CATEGORIES))
NON_PHARMA_CATEGORY = next(
    value for value, _ in Product.Category.choices if value not in PHARMA_CATEGORIES
)
NON_ACTIVE_STATUS = next(
    value for value, _ in Batch.Status.choices if value != Batch.Status.ACTIVE
)


def make_batch(product, **kwargs):
    defaults = {
        "batch_code": "B1",
        "initial_qty": 10,
        "current_qty": 10,
        "total_cost": 10000.00,
        "received_date": timezone.localdate(),
        "expiry_date": None,
        "status": Batch.Status.ACTIVE,
    }
    defaults.update(kwargs)
    return Batch.objects.create(product=product, **defaults)



class NormalizeBarcodeTests(SimpleTestCase):
    def test_none_blank_and_whitespace_return_none(self):
        for value in (None, "", "   ", "\t\n"):
            with self.subTest(value=value):
                self.assertIsNone(normalize_barcode(value))

    def test_strips_surrounding_whitespace(self):
        self.assertEqual(normalize_barcode("  123  "), "123")

    def test_preserves_inner_spaces(self):
        self.assertEqual(normalize_barcode(" 12 34 "), "12 34")


class NormalizeSkuTests(SimpleTestCase):
    def test_none_blank_and_whitespace_return_none(self):
        for value in (None, "", "   "):
            with self.subTest(value=value):
                self.assertIsNone(normalize_sku(value))

    def test_strips_and_uppercases(self):
        self.assertEqual(normalize_sku("  sku-ab1 "), "SKU-AB1")


class NormalizeNameTests(SimpleTestCase):
    def test_collapses_whitespace_and_capitalises_words(self):
        self.assertEqual(
            normalize_name("  paracetamol   extra\tstrength\n"),
            "Paracetamol Extra Strength",
        )

    def test_does_not_lowercase_rest_of_word(self):
        self.assertEqual(normalize_name("aMOX"), "AMOX")

    def test_single_character_word(self):
        self.assertEqual(normalize_name("a"), "A")

    def test_none_and_empty_return_empty_string(self):
        self.assertEqual(normalize_name(None), "")
        self.assertEqual(normalize_name(""), "")
        self.assertEqual(normalize_name("   "), "")


class NormalizeStrengthTests(SimpleTestCase):
    def test_removes_all_whitespace_and_lowercases(self):
        self.assertEqual(normalize_strength(" 500 MG "), "500mg")
        self.assertEqual(normalize_strength("5 mg / 5 ml"), "5mg/5ml")

    def test_none_and_empty_return_empty_string(self):
        self.assertEqual(normalize_strength(None), "")
        self.assertEqual(normalize_strength(""), "")


class CalculateTotalStockTests(SimpleTestCase):
    def test_empty_returns_zero(self):
        self.assertEqual(calculate_total_stock([]), 0)

    def test_sums_quantities(self):
        batches = [stub_batch(current_qty=3), stub_batch(current_qty=7)]
        self.assertEqual(calculate_total_stock(batches), 10)

    def test_none_quantity_counts_as_zero(self):
        batches = [stub_batch(current_qty=None), stub_batch(current_qty=4)]
        self.assertEqual(calculate_total_stock(batches), 4)

    def test_all_none_returns_zero(self):
        self.assertEqual(calculate_total_stock([stub_batch(current_qty=None)]), 0)


class CalculateNearestExpiryTests(SimpleTestCase):
    def test_empty_returns_none(self):
        self.assertIsNone(calculate_nearest_expiry([]))

    def test_all_none_dates_return_none(self):
        batches = [stub_batch(expiry_date=None), stub_batch(expiry_date=None)]
        self.assertIsNone(calculate_nearest_expiry(batches))

    def test_returns_earliest_ignoring_none(self):
        batches = [
            stub_batch(expiry_date=date(2027, 1, 1)),
            stub_batch(expiry_date=None),
            stub_batch(expiry_date=date(2026, 8, 1)),
        ]
        self.assertEqual(calculate_nearest_expiry(batches), date(2026, 8, 1))


class InventoryBatchSerializerTests(SimpleTestCase):
    def test_output_contains_only_declared_fields(self):
        data = InventoryBatchSerializer(
            stub_batch(
                batch_code="B1",
                current_qty=5,
                expiry_date=date(2026, 8, 1),
                expiring_soon=True,
            )
        ).data
        self.assertEqual(
            set(data), {"batch_code", "current_qty", "expiry_date", "expiring_soon"}
        )
        self.assertEqual(data["batch_code"], "B1")
        self.assertTrue(data["expiring_soon"])


class InventoryListSerializerTests(SimpleTestCase):
    def setUp(self):
        self.serializer = InventoryListSerializer()

    def make_obj(self, **kwargs):
        defaults = {
            "batch_count": 1,
            "inventory_batches": [stub_batch(batch_code="B1")],
            "tracks_expiry": True,
            "earliest_expiry": date(2026, 8, 1),
            "expiry_threshold": 90,
        }
        defaults.update(kwargs)
        return SimpleNamespace(**defaults)

    def test_get_batch_code_single_batch(self):
        self.assertEqual(self.serializer.get_batch_code(self.make_obj()), "B1")

    def test_get_batch_code_zero_batches_returns_none(self):
        obj = self.make_obj(batch_count=0, inventory_batches=[])
        self.assertIsNone(self.serializer.get_batch_code(obj))

    def test_get_batch_code_multiple_batches_returns_none(self):
        obj = self.make_obj(
            batch_count=2, inventory_batches=[stub_batch(), stub_batch()]
        )
        self.assertIsNone(self.serializer.get_batch_code(obj))

    def test_get_expiry_date_none_when_not_tracking(self):
        obj = self.make_obj(tracks_expiry=False)
        self.assertIsNone(self.serializer.get_expiry_date(obj))

    def test_get_expiry_date_returns_earliest_expiry(self):
        self.assertEqual(
            self.serializer.get_expiry_date(self.make_obj()), date(2026, 8, 1)
        )

    def test_get_expiry_date_none_when_earliest_is_none(self):
        obj = self.make_obj(earliest_expiry=None)
        self.assertIsNone(self.serializer.get_expiry_date(obj))

    def test_get_expiring_soon_false_when_not_tracking(self):
        obj = self.make_obj(
            tracks_expiry=False,
            inventory_batches=[stub_batch(expiring_soon=True)],
        )
        self.assertFalse(self.serializer.get_expiring_soon(obj))

    def test_get_expiring_soon_false_when_no_earliest_expiry(self):
        obj = self.make_obj(
            earliest_expiry=None,
            inventory_batches=[stub_batch(expiring_soon=True)],
        )
        self.assertFalse(self.serializer.get_expiring_soon(obj))

    def test_get_expiring_soon_false_when_no_threshold(self):
        obj = self.make_obj(
            expiry_threshold=None,
            inventory_batches=[stub_batch(expiring_soon=True)],
        )
        self.assertFalse(self.serializer.get_expiring_soon(obj))

    def test_get_expiring_soon_true_when_any_batch_expiring(self):
        obj = self.make_obj(
            batch_count=2,
            inventory_batches=[
                stub_batch(expiring_soon=False),
                stub_batch(expiring_soon=True),
            ],
        )
        self.assertTrue(self.serializer.get_expiring_soon(obj))

    def test_get_expiring_soon_false_when_no_batch_expiring(self):
        obj = self.make_obj(
            batch_count=2,
            inventory_batches=[
                stub_batch(expiring_soon=False),
                stub_batch(expiring_soon=False),
            ],
        )
        self.assertFalse(self.serializer.get_expiring_soon(obj))

    def test_get_batches_empty_for_zero_or_one(self):
        for count, batches in ((0, []), (1, [stub_batch()])):
            with self.subTest(count=count):
                obj = self.make_obj(batch_count=count, inventory_batches=batches)
                self.assertEqual(self.serializer.get_batches(obj), [])

    def test_get_batches_serialises_when_multiple(self):
        obj = self.make_obj(
            batch_count=2,
            inventory_batches=[
                stub_batch(batch_code="B1"),
                stub_batch(batch_code="B2"),
            ],
        )
        result = self.serializer.get_batches(obj)
        self.assertEqual([b["batch_code"] for b in result], ["B1", "B2"])
        for item in result:
            self.assertEqual(
                set(item),
                {"batch_code", "current_qty", "expiry_date", "expiring_soon"},
            )


class BarcodeQuerySerializerTests(SimpleTestCase):
    def test_padded_code_is_stripped(self):
        serializer = BarcodeQuerySerializer(data={"code": "  12345  "})
        self.assertTrue(serializer.is_valid())
        self.assertEqual(serializer.validated_data["code"], "12345")

    def test_whitespace_only_code_is_invalid(self):
        serializer = BarcodeQuerySerializer(data={"code": "   "})
        self.assertFalse(serializer.is_valid())
        self.assertIn("code", serializer.errors)

    def test_missing_code_is_invalid(self):
        serializer = BarcodeQuerySerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertIn("code", serializer.errors)


class ProductDetailSerializerTests(SimpleTestCase):
    def setUp(self):
        self.serializer = ProductDetailSerializer()

    def make_obj(self, batches, threshold=10):
        return SimpleNamespace(sellable_batches=batches, reorder_threshold=threshold)

    def test_get_total_stock_sums_sellable_batches(self):
        obj = self.make_obj([stub_batch(current_qty=3), stub_batch(current_qty=4)])
        self.assertEqual(self.serializer.get_total_stock(obj), 7)

    def test_get_total_stock_empty(self):
        self.assertEqual(self.serializer.get_total_stock(self.make_obj([])), 0)

    def test_get_nearest_expiry_returns_earliest(self):
        obj = self.make_obj(
            [
                stub_batch(expiry_date=date(2027, 1, 1)),
                stub_batch(expiry_date=date(2026, 9, 1)),
            ]
        )
        self.assertEqual(self.serializer.get_nearest_expiry(obj), date(2026, 9, 1))

    def test_get_nearest_expiry_empty(self):
        self.assertIsNone(self.serializer.get_nearest_expiry(self.make_obj([])))

    def test_is_low_stock_below_threshold(self):
        obj = self.make_obj([stub_batch(current_qty=9)], threshold=10)
        self.assertTrue(self.serializer.get_is_low_stock(obj))

    def test_is_low_stock_equal_to_threshold(self):
        obj = self.make_obj([stub_batch(current_qty=10)], threshold=10)
        self.assertTrue(self.serializer.get_is_low_stock(obj))

    def test_is_low_stock_above_threshold(self):
        obj = self.make_obj([stub_batch(current_qty=11)], threshold=10)
        self.assertFalse(self.serializer.get_is_low_stock(obj))

    def test_is_low_stock_zero_stock_zero_threshold(self):
        self.assertTrue(self.serializer.get_is_low_stock(self.make_obj([], threshold=0)))


class ProductConflictTests(SimpleTestCase):
    def test_active_existing_product(self):
        existing = SimpleNamespace(full_name="Paracetamol 500mg", is_active=True, id=1)
        exc = ProductConflict("barcode", "This barcode", existing)
        self.assertEqual(exc.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(exc.detail["field"], "barcode")
        self.assertFalse(exc.detail["can_reactivate"])
        self.assertNotIn("product_id", exc.detail)
        self.assertIn("Paracetamol 500mg", exc.detail["message"])
        self.assertNotIn("reactivated", exc.detail["message"])

    def test_inactive_existing_product(self):
        existing = SimpleNamespace(full_name="Paracetamol 500mg", is_active=False, id=7)
        exc = ProductConflict("sku", "This SKU", existing)
        self.assertTrue(exc.detail["can_reactivate"])
        self.assertEqual(exc.detail["product_id"], 7)
        self.assertIn("reactivated", exc.detail["message"])


class BatchInputSerializerTests(SimpleTestCase):
    def setUp(self):
        patcher = patch.object(timezone, "localdate", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)

    def build(self, **overrides):
        data = {"initial_qty": 10, "total_cost": "50.00"}
        data.update(overrides)
        return BatchInputSerializer(data=data)

    def test_yesterday_is_invalid(self):
        serializer = self.build(expiry_date=(TODAY - timedelta(days=1)).isoformat())
        self.assertFalse(serializer.is_valid())
        self.assertIn("expiry_date", serializer.errors)

    def test_today_is_valid(self):
        self.assertTrue(self.build(expiry_date=TODAY.isoformat()).is_valid())

    def test_future_date_is_valid(self):
        serializer = self.build(expiry_date=(TODAY + timedelta(days=1)).isoformat())
        self.assertTrue(serializer.is_valid())

    def test_null_expiry_is_valid(self):
        self.assertTrue(self.build(expiry_date=None).is_valid())

    def test_omitted_expiry_is_valid(self):
        self.assertTrue(self.build().is_valid())


class ProductCreateSerializerTests(TestCase):
    def setUp(self):
        patcher = patch.object(timezone, "localdate", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)

    def payload(self, **overrides):
        data = {
            "name": "Amoxicillin",
            "strength": "250 mg",
            "price": "150.00",
            "category": Product.Category.PRESCRIPTION,
        }
        data.update(overrides)
        return data

    def batch_payload(self, **overrides):
        data = {
            "batch_code": "lot-1",
            "initial_qty": 20,
            "total_cost": "1000.00",
            "expiry_date": (TODAY + timedelta(days=200)).isoformat(),
        }
        data.update(overrides)
        return data

    def test_blank_and_null_barcode_normalise_to_none(self):
        for value in ("", None, "   "):
            with self.subTest(value=value):
                serializer = ProductCreateSerializer(data=self.payload(barcode=value))
                self.assertTrue(serializer.is_valid(), serializer.errors)
                self.assertIsNone(serializer.validated_data["barcode"])

    def test_duplicate_barcode_raises_conflict(self):
        make_product(barcode="123", name="Other", strength="")
        serializer = ProductCreateSerializer(data=self.payload(barcode=" 123 "))
        with self.assertRaises(ProductConflict) as ctx:
            serializer.is_valid()
        self.assertEqual(ctx.exception.detail["field"], "barcode")
        self.assertFalse(ctx.exception.detail["can_reactivate"])

    def test_duplicate_barcode_of_inactive_product_offers_reactivation(self):
        existing = make_product(barcode="123", name="Other", strength="", is_active=False)
        serializer = ProductCreateSerializer(data=self.payload(barcode="123"))
        with self.assertRaises(ProductConflict) as ctx:
            serializer.is_valid()
        self.assertTrue(ctx.exception.detail["can_reactivate"])
        self.assertEqual(ctx.exception.detail["product_id"], existing.id)

    def test_blank_sku_normalises_to_none(self):
        for value in ("", None):
            with self.subTest(value=value):
                serializer = ProductCreateSerializer(data=self.payload(sku=value))
                self.assertTrue(serializer.is_valid(), serializer.errors)
                self.assertIsNone(serializer.validated_data["sku"])

    def test_sku_is_uppercased(self):
        serializer = ProductCreateSerializer(data=self.payload(sku="abc-1"))
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["sku"], "ABC-1")

    def test_duplicate_sku_is_case_insensitive_conflict(self):
        make_product(sku="ABC-1", name="Other", strength="")
        serializer = ProductCreateSerializer(data=self.payload(sku="abc-1"))
        with self.assertRaises(ProductConflict) as ctx:
            serializer.is_valid()
        self.assertEqual(ctx.exception.detail["field"], "sku")

    def test_name_and_strength_are_normalised(self):
        serializer = ProductCreateSerializer(
            data=self.payload(name="amoxicillin  forte", strength="250 MG")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["name"], "Amoxicillin Forte")
        self.assertEqual(serializer.validated_data["strength"], "250mg")

    def test_duplicate_name_and_strength_is_case_insensitive_conflict(self):
        make_product(name="Paracetamol", strength="500mg")
        serializer = ProductCreateSerializer(
            data=self.payload(name="paracetamol", strength="500 MG")
        )
        with self.assertRaises(ProductConflict) as ctx:
            serializer.is_valid()
        self.assertEqual(ctx.exception.detail["field"], "name")

    def test_same_name_different_strength_is_allowed(self):
        make_product(name="Paracetamol", strength="500mg")
        serializer = ProductCreateSerializer(
            data=self.payload(name="Paracetamol", strength="1000mg")
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_same_name_with_empty_strength_on_both_conflicts(self):
        make_product(name="Bandage", strength="")
        data = self.payload(name="bandage")
        del data["strength"]
        serializer = ProductCreateSerializer(data=data)
        with self.assertRaises(ProductConflict):
            serializer.is_valid()

    def test_conflict_on_inactive_name_match_offers_reactivation(self):
        existing = make_product(name="Paracetamol", strength="500mg", is_active=False)
        serializer = ProductCreateSerializer(
            data=self.payload(name="Paracetamol", strength="500mg")
        )
        with self.assertRaises(ProductConflict) as ctx:
            serializer.is_valid()
        self.assertTrue(ctx.exception.detail["can_reactivate"])
        self.assertEqual(ctx.exception.detail["product_id"], existing.id)

    def test_is_pharma_inferred_true_for_pharma_category(self):
        for category in (
            Product.Category.PRESCRIPTION,
            Product.Category.OTC,
            Product.Category.MEDICAL_SUPPLIES,
        ):
            with self.subTest(category=category):
                serializer = ProductCreateSerializer(
                    data=self.payload(category=category)
                )
                self.assertTrue(serializer.is_valid(), serializer.errors)
                self.assertTrue(serializer.validated_data["is_pharma"])

    def test_is_pharma_inferred_false_for_non_pharma_category(self):
        serializer = ProductCreateSerializer(
            data=self.payload(category=Product.Category.VITAMINS)
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertFalse(serializer.validated_data["is_pharma"])

    def test_is_pharma_inferred_false_when_category_omitted(self):
        data = self.payload()
        del data["category"]
        serializer = ProductCreateSerializer(data=data)
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertFalse(serializer.validated_data["is_pharma"])

    def test_explicit_is_pharma_overrides_category(self):
        serializer = ProductCreateSerializer(
            data=self.payload(category=Product.Category.OTC, is_pharma=False)
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertFalse(serializer.validated_data["is_pharma"])

    def test_batch_without_expiry_fails_when_tracks_expiry_omitted(self):
        batch = self.batch_payload()
        del batch["expiry_date"]
        serializer = ProductCreateSerializer(data=self.payload(batch=batch))
        self.assertFalse(serializer.is_valid())
        self.assertIn("batch", serializer.errors)

    def test_batch_with_null_expiry_fails_when_tracks_expiry_true(self):
        serializer = ProductCreateSerializer(
            data=self.payload(
                tracks_expiry=True, batch=self.batch_payload(expiry_date=None)
            )
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("batch", serializer.errors)

    def test_batch_with_expiry_fails_when_not_tracking_expiry(self):
        serializer = ProductCreateSerializer(
            data=self.payload(tracks_expiry=False, batch=self.batch_payload())
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("batch", serializer.errors)

    def test_batch_with_expiry_passes_when_tracking_expiry(self):
        serializer = ProductCreateSerializer(
            data=self.payload(tracks_expiry=True, batch=self.batch_payload())
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_batch_without_expiry_passes_when_not_tracking_expiry(self):
        batch = self.batch_payload()
        del batch["expiry_date"]
        serializer = ProductCreateSerializer(
            data=self.payload(tracks_expiry=False, batch=batch)
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_no_batch_passes_regardless_of_tracks_expiry(self):
        for tracks in (True, False):
            with self.subTest(tracks_expiry=tracks):
                serializer = ProductCreateSerializer(
                    data=self.payload(
                        name=f"Item {tracks}", tracks_expiry=tracks
                    )
                )
                self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_barcode_conflict_raised_before_sku_conflict(self):
        make_product(barcode="111", name="One", strength="")
        make_product(sku="SKU-X", name="Two", strength="")
        serializer = ProductCreateSerializer(
            data=self.payload(barcode="111", sku="SKU-X")
        )
        with self.assertRaises(ProductConflict) as ctx:
            serializer.is_valid()
        self.assertEqual(ctx.exception.detail["field"], "barcode")

    def test_create_without_batch_creates_only_product(self):
        serializer = ProductCreateSerializer(data=self.payload())
        self.assertTrue(serializer.is_valid(), serializer.errors)
        product = serializer.save()
        self.assertEqual(Product.objects.count(), 1)
        self.assertEqual(Batch.objects.count(), 0)
        self.assertEqual(product.name, "Amoxicillin")
        self.assertEqual(product.strength, "250mg")

    def test_create_with_batch_creates_linked_batch(self):
        serializer = ProductCreateSerializer(
            data=self.payload(batch=self.batch_payload())
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        product = serializer.save()
        batch = Batch.objects.get()
        self.assertEqual(batch.product, product)
        self.assertEqual(batch.initial_qty, 20)
        self.assertEqual(batch.current_qty, 20)
        self.assertEqual(batch.batch_code, "LOT-1")

    def test_product_rolled_back_when_batch_creation_fails(self):
        serializer = ProductCreateSerializer(
            data=self.payload(batch=self.batch_payload())
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        with patch.object(Batch.objects, "create", side_effect=RuntimeError("boom")):
            with self.assertRaises(RuntimeError):
                serializer.save()
        self.assertEqual(Product.objects.count(), 0)


class ProductImageSerializerTests(SimpleTestCase):
    def test_missing_image_is_invalid(self):
        serializer = ProductImageSerializer(data={})
        self.assertFalse(serializer.is_valid())
        self.assertIn("image", serializer.errors)

    def test_null_image_is_invalid(self):
        serializer = ProductImageSerializer(data={"image": None})
        self.assertFalse(serializer.is_valid())
        self.assertIn("image", serializer.errors)


class ValidateExpiryDateTests(SimpleTestCase):
    @patch("django.utils.timezone.localdate", return_value=TODAY)
    def test_today_is_valid(self, _):
        self.assertEqual(validate_expiry_date(TODAY), TODAY)

    @patch("django.utils.timezone.localdate", return_value=TODAY)
    def test_yesterday_raises(self, _):
        with self.assertRaises(serializers.ValidationError):
            validate_expiry_date(TODAY - timedelta(days=1))

    @patch("django.utils.timezone.localdate", return_value=TODAY)
    def test_future_date_is_valid(self, _):
        future = TODAY + timedelta(days=1)
        self.assertEqual(validate_expiry_date(future), future)

    @patch("django.utils.timezone.localdate", return_value=TODAY)
    def test_none_passes_through(self, _):
        self.assertIsNone(validate_expiry_date(None))


@patch("inventory.serializers.IMPORT_BATCH_COLUMNS", ["batch_code", "qty"])
@patch("inventory.serializers.IMPORT_PRODUCT_COLUMNS", ["name", "price"])
class BuildImportPayloadTests(SimpleTestCase):
    def test_values_are_stripped(self, *_):
        self.assertEqual(
            build_import_payload({"name": "  Panadol ", "price": " 5 "}),
            {"name": "Panadol", "price": "5"},
        )

    def test_blank_whitespace_and_none_values_are_dropped(self, *_):
        row = {"name": "Panadol", "price": "   ", "batch_code": None}
        self.assertEqual(build_import_payload(row), {"name": "Panadol"})

    def test_missing_columns_are_dropped(self, *_):
        self.assertEqual(build_import_payload({"name": "Panadol"}), {"name": "Panadol"})

    def test_unknown_columns_are_ignored(self, *_):
        row = {"name": "Panadol", "colour": "red"}
        self.assertEqual(build_import_payload(row), {"name": "Panadol"})

    def test_batch_key_added_when_batch_column_has_value(self, *_):
        row = {"name": "Panadol", "batch_code": " B1 ", "qty": ""}
        self.assertEqual(
            build_import_payload(row),
            {"name": "Panadol", "batch": {"batch_code": "B1"}},
        )

    def test_batch_key_absent_when_batch_columns_blank(self, *_):
        row = {"name": "Panadol", "batch_code": " ", "qty": None}
        self.assertNotIn("batch", build_import_payload(row))

    def test_batch_only_row(self, *_):
        self.assertEqual(
            build_import_payload({"qty": "5"}), {"batch": {"qty": "5"}}
        )

    def test_all_blank_row_returns_empty_dict(self, *_):
        self.assertEqual(build_import_payload({"name": "", "qty": "  "}), {})
        self.assertEqual(build_import_payload({}), {})


class BatchDetailSerializerTests(SimpleTestCase):
    def make_obj(self, **kwargs):
        defaults = {
            "id": 1,
            "batch_code": "B1",
            "initial_qty": 10,
            "current_qty": 5,
            "received_date": TODAY,
            "expiry_date": date(2026, 8, 1),
            "expiring_soon": True,
            "status": Batch.Status.ACTIVE,
        }
        defaults.update(kwargs)
        return SimpleNamespace(**defaults)

    def test_output_contains_only_declared_fields(self):
        data = BatchDetailSerializer(self.make_obj()).data
        self.assertEqual(
            set(data),
            {
                "id",
                "batch_code",
                "initial_qty",
                "current_qty",
                "received_date",
                "expiry_date",
                "expiring_soon",
                "status",
            },
        )

    def test_expiring_soon_reflects_source_value(self):
        for value in (True, False):
            with self.subTest(value=value):
                data = BatchDetailSerializer(self.make_obj(expiring_soon=value)).data
                self.assertIs(data["expiring_soon"], value)

    def test_null_expiry_date_serialises_as_none(self):
        data = BatchDetailSerializer(self.make_obj(expiry_date=None)).data
        self.assertIsNone(data["expiry_date"])


@patch("inventory.serializers.expiry_rule_error", return_value=None)
class BatchCreateSerializerTests(TestCase):
    def setUp(self):
        self.product = make_product(tracks_expiry=True)
        self.serializer = BatchCreateSerializer(context={"product": self.product})

    def test_inactive_product_raises_on_product_key(self, mock_rule):
        self.product.is_active = False
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.validate({"batch_code": "B1"})
        self.assertIn("product", cm.exception.detail)

    def test_inactive_check_runs_before_expiry_rule(self, mock_rule):
        mock_rule.return_value = "Expiry required."
        self.product.is_active = False
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.validate({})
        self.assertIn("product", cm.exception.detail)
        self.assertNotIn("expiry_date", cm.exception.detail)
        mock_rule.assert_not_called()

    def test_expiry_rule_error_maps_to_expiry_date_key(self, mock_rule):
        mock_rule.return_value = "Expiry required."
        expiry = date(2027, 1, 1)
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.validate({"expiry_date": expiry})
        self.assertEqual(str(cm.exception.detail["expiry_date"]), "Expiry required.")
        mock_rule.assert_called_once_with(True, expiry)

    def test_missing_expiry_date_is_passed_as_none(self, mock_rule):
        self.serializer.validate({})
        mock_rule.assert_called_once_with(True, None)

    def test_duplicate_batch_code_on_same_product_raises(self, mock_rule):
        make_batch(self.product, batch_code="B1")
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.validate({"batch_code": "B1"})
        self.assertIn("batch_code", cm.exception.detail)
        self.assertIn("B1", str(cm.exception.detail["batch_code"]))

    def test_same_batch_code_on_other_product_is_allowed(self, mock_rule):
        other = make_product(name="Ibuprofen")
        make_batch(other, batch_code="B1")
        attrs = {"batch_code": "B1"}
        self.assertEqual(self.serializer.validate(attrs), attrs)

    def test_blank_batch_code_skips_duplicate_check(self, mock_rule):
        attrs = {"batch_code": ""}
        self.assertEqual(self.serializer.validate(attrs), attrs)

    @patch("inventory.serializers.Batch.objects.create")
    def test_create_attaches_context_product(self, mock_create, mock_rule):
        validated = {"batch_code": "B9", "initial_qty": 3}
        result = self.serializer.create(validated)
        mock_create.assert_called_once_with(product=self.product, **validated)
        self.assertEqual(result, mock_create.return_value)


@patch("inventory.serializers.expiry_rule_error", return_value=None)
class ProductUpdateSerializerTests(TestCase):
    def setUp(self):
        self.instance = make_product(name="Paracetamol", strength="500mg", tracks_expiry=True)

    def serializer(self, data):
        return ProductUpdateSerializer(self.instance, data=data, partial=True)

    def test_barcode_blank_becomes_none(self, _):
        for value in ("", "   ", None):
            with self.subTest(value=value):
                serializer = self.serializer({"barcode": value})
                self.assertTrue(serializer.is_valid(), serializer.errors)
                self.assertIsNone(serializer.validated_data["barcode"])

    def test_barcode_is_normalized(self, _):
        serializer = self.serializer({"barcode": "  123 "})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["barcode"], "123")

    def test_barcode_conflict_raises_product_conflict(self, _):
        make_product(name="Other", barcode="123")
        with self.assertRaises(ProductConflict):
            self.serializer({"barcode": " 123 "}).is_valid()

    def test_own_barcode_is_not_a_conflict(self, _):
        self.instance.barcode = "123"
        self.instance.save()
        serializer = self.serializer({"barcode": " 123 "})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_sku_blank_becomes_none(self, _):
        serializer = self.serializer({"sku": "  "})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertIsNone(serializer.validated_data["sku"])

    def test_sku_is_normalized(self, _):
        serializer = self.serializer({"sku": " ab-1 "})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["sku"], "AB-1")

    def test_sku_conflict_raises_product_conflict(self, _):
        make_product(name="Other", sku="AB-1")
        with self.assertRaises(ProductConflict):
            self.serializer({"sku": "ab-1"}).is_valid()

    def test_own_sku_is_not_a_conflict(self, _):
        self.instance.sku = "AB-1"
        self.instance.save()
        serializer = self.serializer({"sku": "ab-1"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_name_and_strength_conflict_is_case_insensitive(self, _):
        make_product(name="Ibuprofen", strength="500mg")
        with self.assertRaises(ProductConflict):
            self.serializer({"name": "ibuprofen"}).is_valid()

    def test_name_change_compares_against_instance_strength(self, _):
        make_product(name="Ibuprofen", strength="250mg")
        serializer = self.serializer({"name": "Ibuprofen"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_strength_change_compares_against_instance_name(self, _):
        make_product(name="Paracetamol", strength="250mg")
        with self.assertRaises(ProductConflict):
            self.serializer({"strength": "250 MG"}).is_valid()

    def test_normalized_name_and_strength_are_written_back(self, _):
        serializer = self.serializer({"name": "  new   name ", "strength": "5 MG"})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["name"], "New Name")
        self.assertEqual(serializer.validated_data["strength"], "5mg")

    def test_unchanged_name_and_strength_do_not_conflict_with_self(self, _):
        serializer = self.serializer({"name": "paracetamol", "strength": "500 MG"})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_untouched_name_and_strength_skip_conflict_check(self, _):
        serializer = self.serializer({"price": "50.00"})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertNotIn("name", serializer.validated_data)
        self.assertNotIn("strength", serializer.validated_data)

    def test_category_derives_is_pharma_true(self, _):
        serializer = self.serializer({"category": PHARMA_CATEGORY})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertIs(serializer.validated_data["is_pharma"], True)

    def test_category_derives_is_pharma_false(self, _):
        serializer = self.serializer({"category": NON_PHARMA_CATEGORY})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertIs(serializer.validated_data["is_pharma"], False)

    def test_explicit_is_pharma_is_not_overridden(self, _):
        serializer = self.serializer({"category": PHARMA_CATEGORY, "is_pharma": False})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertIs(serializer.validated_data["is_pharma"], False)

    def test_is_pharma_not_set_without_category(self, _):
        serializer = self.serializer({"price": "50.00"})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertNotIn("is_pharma", serializer.validated_data)

    def test_tracks_expiry_change_with_conflicting_active_batch_errors(self, mock_rule):
        mock_rule.return_value = "Expiry date required."
        make_batch(self.instance, batch_code="B7", expiry_date=None)
        serializer = self.serializer({"tracks_expiry": False})
        self.assertFalse(serializer.is_valid())
        self.assertIn("B7", str(serializer.errors["tracks_expiry"]))
        mock_rule.assert_called_once_with(False, None)

    def test_tracks_expiry_change_ignores_non_active_batches(self, mock_rule):
        mock_rule.return_value = "Expiry date required."
        make_batch(self.instance, status=NON_ACTIVE_STATUS)
        serializer = self.serializer({"tracks_expiry": False})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        mock_rule.assert_not_called()

    def test_unchanged_tracks_expiry_skips_batch_check(self, mock_rule):
        make_batch(self.instance)
        serializer = self.serializer({"tracks_expiry": True})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        mock_rule.assert_not_called()

    def test_tracks_expiry_change_with_no_batches_passes(self, mock_rule):
        serializer = self.serializer({"tracks_expiry": False})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        mock_rule.assert_not_called()

    def test_tracks_expiry_change_with_compatible_batches_passes(self, mock_rule):
        make_batch(self.instance)
        serializer = self.serializer({"tracks_expiry": False})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        mock_rule.assert_called_once()


class BulkProductIdsSerializerTests(TestCase):
    def setUp(self):
        self.p1 = make_product(name="One")
        self.p2 = make_product(name="Two")

    def test_duplicate_ids_are_deduped_preserving_order(self):
        serializer = BulkProductIdsSerializer(
            data={"ids": [self.p2.pk, self.p1.pk, self.p2.pk]}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.validated_data["ids"], [self.p2.pk, self.p1.pk])

    def test_validated_data_exposes_products(self):
        serializer = BulkProductIdsSerializer(data={"ids": [self.p1.pk, self.p2.pk]})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(
            {p.pk for p in serializer.validated_data["products"]},
            {self.p1.pk, self.p2.pk},
        )

    def test_empty_list_is_invalid(self):
        serializer = BulkProductIdsSerializer(data={"ids": []})
        self.assertFalse(serializer.is_valid())
        self.assertIn("ids", serializer.errors)

    def test_zero_and_negative_ids_are_invalid(self):
        for value in (0, -1):
            with self.subTest(value=value):
                serializer = BulkProductIdsSerializer(data={"ids": [value]})
                self.assertFalse(serializer.is_valid())

    @patch("inventory.serializers.Product.objects.filter")
    def test_exactly_max_ids_is_valid(self, mock_filter):
        ids = list(range(1, BULK_MAX_IDS + 1))
        mock_filter.return_value = [SimpleNamespace(pk=i, is_active=True) for i in ids]
        serializer = BulkProductIdsSerializer(data={"ids": ids})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_more_than_max_ids_is_invalid(self):
        serializer = BulkProductIdsSerializer(
            data={"ids": list(range(1, BULK_MAX_IDS + 2))}
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("ids", serializer.errors)

    def test_missing_ids_are_reported_sorted(self):
        serializer = BulkProductIdsSerializer(
            data={"ids": [self.p1.pk, 99999, 88888]}
        )
        self.assertFalse(serializer.is_valid())
        message = str(serializer.errors["ids"])
        self.assertIn("not found", message)
        self.assertIn("[88888, 99999]", message)

    def test_inactive_ids_are_reported_sorted(self):
        a = make_product(name="A", is_active=False)
        b = make_product(name="B", is_active=False)
        serializer = BulkProductIdsSerializer(data={"ids": [b.pk, a.pk, self.p1.pk]})
        self.assertFalse(serializer.is_valid())
        message = str(serializer.errors["ids"])
        self.assertIn("inactive", message)
        self.assertIn(f"[{a.pk}, {b.pk}]", message)

    def test_missing_is_reported_before_inactive(self):
        inactive = make_product(name="Inactive", is_active=False)
        serializer = BulkProductIdsSerializer(data={"ids": [inactive.pk, 99999]})
        self.assertFalse(serializer.is_valid())
        message = str(serializer.errors["ids"])
        self.assertIn("not found", message)
        self.assertNotIn("inactive", message)


class BulkDeleteSerializerTests(TestCase):
    def setUp(self):
        self.p1 = make_product(name="One")
        self.p2 = make_product(name="Two")
        self.p3 = make_product(name="Three")

    def test_active_batch_with_stock_blocks_deletion_and_lists_sorted_ids(self):
        make_batch(self.p2, current_qty=3)
        make_batch(self.p1, current_qty=1)
        serializer = BulkDeleteSerializer(
            data={"ids": [self.p2.pk, self.p1.pk, self.p3.pk]}
        )
        self.assertFalse(serializer.is_valid())
        message = str(serializer.errors["ids"])
        self.assertIn("still have stock", message)
        self.assertIn(f"[{self.p1.pk}, {self.p2.pk}]", message)
        self.assertNotIn(str(self.p3.pk), message)

    def test_zero_qty_batch_does_not_block(self):
        make_batch(self.p1, current_qty=0)
        serializer = BulkDeleteSerializer(data={"ids": [self.p1.pk]})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_non_active_batch_with_qty_does_not_block(self):
        make_batch(self.p1, current_qty=5, status=NON_ACTIVE_STATUS)
        serializer = BulkDeleteSerializer(data={"ids": [self.p1.pk]})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_product_without_batches_does_not_block(self):
        serializer = BulkDeleteSerializer(data={"ids": [self.p1.pk]})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_base_validation_errors_still_apply(self):
        serializer = BulkDeleteSerializer(data={"ids": [99999]})
        self.assertFalse(serializer.is_valid())
        self.assertIn("not found", str(serializer.errors["ids"]))

    def test_other_products_stock_does_not_block(self):
        make_batch(self.p2, current_qty=5)
        serializer = BulkDeleteSerializer(data={"ids": [self.p1.pk]})
        self.assertTrue(serializer.is_valid(), serializer.errors)

    def test_create_soft_deletes_only_targeted_products(self):
        serializer = BulkDeleteSerializer(data={"ids": [self.p1.pk, self.p2.pk]})
        self.assertTrue(serializer.is_valid(), serializer.errors)
        count = serializer.save()
        self.assertEqual(count, 2)
        for product in (self.p1, self.p2, self.p3):
            product.refresh_from_db()
        self.assertFalse(self.p1.is_active)
        self.assertFalse(self.p2.is_active)
        self.assertTrue(self.p3.is_active)


class BulkCategoryChangeSerializerTests(TestCase):
    def setUp(self):
        self.p1 = make_product(name="One", category=NON_PHARMA_CATEGORY, is_pharma=False)
        self.p2 = make_product(name="Two", category=NON_PHARMA_CATEGORY, is_pharma=False)
        self.untouched = make_product(
            name="Untouched", category=NON_PHARMA_CATEGORY, is_pharma=False
        )

    def test_invalid_category_is_rejected(self):
        serializer = BulkCategoryChangeSerializer(
            data={"ids": [self.p1.pk], "category": "not-a-category"}
        )
        self.assertFalse(serializer.is_valid())
        self.assertIn("category", serializer.errors)

    def test_missing_category_is_rejected(self):
        serializer = BulkCategoryChangeSerializer(data={"ids": [self.p1.pk]})
        self.assertFalse(serializer.is_valid())
        self.assertIn("category", serializer.errors)

    def test_create_to_pharma_category_sets_is_pharma_true(self):
        serializer = BulkCategoryChangeSerializer(
            data={"ids": [self.p1.pk, self.p2.pk], "category": PHARMA_CATEGORY}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save(), 2)
        for product in (self.p1, self.p2):
            product.refresh_from_db()
            self.assertEqual(product.category, PHARMA_CATEGORY)
            self.assertTrue(product.is_pharma)

    def test_create_to_non_pharma_category_sets_is_pharma_false(self):
        self.p1.category = PHARMA_CATEGORY
        self.p1.is_pharma = True
        self.p1.save()
        serializer = BulkCategoryChangeSerializer(
            data={"ids": [self.p1.pk], "category": NON_PHARMA_CATEGORY}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        self.assertEqual(serializer.save(), 1)
        self.p1.refresh_from_db()
        self.assertEqual(self.p1.category, NON_PHARMA_CATEGORY)
        self.assertFalse(self.p1.is_pharma)

    def test_products_not_in_ids_are_untouched(self):
        serializer = BulkCategoryChangeSerializer(
            data={"ids": [self.p1.pk], "category": PHARMA_CATEGORY}
        )
        self.assertTrue(serializer.is_valid(), serializer.errors)
        serializer.save()
        self.untouched.refresh_from_db()
        self.assertEqual(self.untouched.category, NON_PHARMA_CATEGORY)
        self.assertFalse(self.untouched.is_pharma)


def passthrough_payload(row):
    return {key: value.strip() for key, value in row.items() if value and value.strip()}


def csv_file(content, name="products.csv"):
    if isinstance(content, str):
        content = content.encode("utf-8")
    return SimpleUploadedFile(name, content)


@patch("inventory.serializers.build_import_payload", side_effect=passthrough_payload)
class ProductImportValidateFileTests(SimpleTestCase):
    def setUp(self):
        self.serializer = ProductImportSerializer()

    def test_non_csv_extension_is_rejected(self, _):
        with self.assertRaises(serializers.ValidationError):
            self.serializer.validate_file(csv_file("name\nA\n", name="products.txt"))

    def test_uppercase_csv_extension_is_accepted(self, _):
        rows = self.serializer.validate_file(csv_file("name\nA\n", name="PRODUCTS.CSV"))
        self.assertEqual(rows, [(2, {"name": "A"})])

    def test_file_at_size_limit_is_valid(self, _):
        content = "name\nA\n"
        with patch("inventory.serializers.IMPORT_MAX_FILE_SIZE", len(content)):
            rows = self.serializer.validate_file(csv_file(content))
        self.assertEqual(len(rows), 1)

    def test_file_over_size_limit_is_rejected(self, _):
        content = "name\nA\n"
        with patch("inventory.serializers.IMPORT_MAX_FILE_SIZE", len(content) - 1):
            with self.assertRaises(serializers.ValidationError):
                self.serializer.validate_file(csv_file(content))

    def test_non_utf8_file_is_rejected(self, _):
        with self.assertRaises(serializers.ValidationError):
            self.serializer.validate_file(csv_file(b"name\n\xff\xfe\x00A\n"))

    def test_utf8_bom_is_handled(self, _):
        rows = self.serializer.validate_file(csv_file("\ufeffname\nA\n"))
        self.assertEqual(rows, [(2, {"name": "A"})])

    def test_empty_file_is_rejected(self, _):
        with self.assertRaises(serializers.ValidationError):
            self.serializer.validate_file(csv_file(b""))

    def test_header_only_file_has_no_data_rows(self, _):
        with self.assertRaises(serializers.ValidationError):
            self.serializer.validate_file(csv_file("name,price\n"))

    def test_only_blank_rows_has_no_data_rows(self, _):
        with self.assertRaises(serializers.ValidationError):
            self.serializer.validate_file(csv_file("name,price\n,\n ,  \n"))

    def test_headers_are_lowercased_and_stripped(self, _):
        rows = self.serializer.validate_file(csv_file(" Name , PRICE \nA,5\n"))
        self.assertEqual(rows, [(2, {"name": "A", "price": "5"})])

    def test_blank_rows_are_skipped_but_still_counted_in_row_numbers(self, _):
        rows = self.serializer.validate_file(csv_file("name,price\nA,1\n,\nB,2\n"))
        self.assertEqual(
            rows,
            [(2, {"name": "A", "price": "1"}), (4, {"name": "B", "price": "2"})],
        )

    def test_exactly_max_rows_is_valid(self, _):
        with patch("inventory.serializers.IMPORT_MAX_ROWS", 2):
            rows = self.serializer.validate_file(csv_file("name\nA\nB\n"))
        self.assertEqual(len(rows), 2)

    def test_more_than_max_rows_is_rejected(self, _):
        with patch("inventory.serializers.IMPORT_MAX_ROWS", 2):
            with self.assertRaises(serializers.ValidationError):
                self.serializer.validate_file(csv_file("name\nA\nB\nC\n"))

    def test_blank_rows_do_not_count_towards_max_rows(self, _):
        with patch("inventory.serializers.IMPORT_MAX_ROWS", 2):
            rows = self.serializer.validate_file(csv_file("name,price\nA,1\n,\n,\nB,2\n"))
        self.assertEqual(len(rows), 2)


def mock_row(valid=True, errors=None):
    row = MagicMock()
    row.is_valid.return_value = valid
    row.errors = errors or {}
    return row


@patch("inventory.serializers.ProductCreateSerializer")
class ProductImportCreateTests(TestCase):
    def setUp(self):
        self.serializer = ProductImportSerializer()

    def test_all_valid_rows_are_saved(self, mock_cls):
        rows = [mock_row(), mock_row(), mock_row()]
        mock_cls.side_effect = rows
        result = self.serializer.create(
            {"file": [(2, {"name": "A"}), (3, {"name": "B"}), (4, {"name": "C"})]}
        )
        self.assertEqual(result, {"created": 3, "skipped": 0})
        for row in rows:
            row.save.assert_called_once()

    def test_each_row_payload_is_passed_to_serializer(self, mock_cls):
        mock_cls.side_effect = [mock_row(), mock_row()]
        self.serializer.create({"file": [(2, {"name": "A"}), (3, {"name": "B"})]})
        self.assertEqual(
            [call.kwargs["data"] for call in mock_cls.call_args_list],
            [{"name": "A"}, {"name": "B"}],
        )

    def test_product_conflict_row_is_skipped_not_errored(self, mock_cls):
        existing = make_product(name="Existing")
        conflict_row = mock_row()
        conflict_row.is_valid.side_effect = ProductConflict(
            "name", "This name and strength combination", existing
        )
        ok_row = mock_row()
        mock_cls.side_effect = [conflict_row, ok_row]
        result = self.serializer.create({"file": [(2, {"name": "A"}), (3, {"name": "B"})]})
        self.assertEqual(result, {"created": 1, "skipped": 1})
        conflict_row.save.assert_not_called()
        ok_row.save.assert_called_once()

    def test_invalid_rows_are_collected_with_row_numbers(self, mock_cls):
        mock_cls.side_effect = [
            mock_row(valid=False, errors={"name": ["bad"]}),
            mock_row(),
            mock_row(valid=False, errors={"price": ["worse"]}),
        ]
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.create(
                {"file": [(2, {"a": "1"}), (3, {"a": "2"}), (5, {"a": "3"})]}
            )
        rows = cm.exception.detail["rows"]
        self.assertEqual([int(item["row"]) for item in rows], [2, 5])
        self.assertIn("name", rows[0]["errors"])
        self.assertIn("price", rows[1]["errors"])

    def test_invalid_row_does_not_stop_processing_later_rows(self, mock_cls):
        rows = [mock_row(valid=False, errors={"name": ["bad"]}), mock_row(valid=False, errors={"name": ["bad"]})]
        mock_cls.side_effect = rows
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.create({"file": [(2, {"a": "1"}), (3, {"a": "2"})]})
        self.assertEqual(len(cm.exception.detail["rows"]), 2)

    def test_any_error_rolls_back_previously_saved_rows(self, mock_cls):
        valid_row = mock_row()
        valid_row.save.side_effect = lambda: make_product(name="Saved")
        mock_cls.side_effect = [valid_row, mock_row(valid=False, errors={"name": ["bad"]})]
        before = Product.objects.count()
        with self.assertRaises(serializers.ValidationError):
            self.serializer.create({"file": [(2, {"a": "1"}), (3, {"a": "2"})]})
        valid_row.save.assert_called_once()
        self.assertEqual(Product.objects.count(), before)

    def test_skipped_and_error_rows_together_still_raise(self, mock_cls):
        existing = make_product(name="Existing")
        conflict_row = mock_row()
        conflict_row.is_valid.side_effect = ProductConflict("name", "This name", existing)
        mock_cls.side_effect = [
            conflict_row,
            mock_row(valid=False, errors={"name": ["bad"]}),
        ]
        with self.assertRaises(serializers.ValidationError) as cm:
            self.serializer.create({"file": [(2, {"a": "1"}), (3, {"a": "2"})]})
        self.assertEqual([int(item["row"]) for item in cm.exception.detail["rows"]], [3])

    def test_only_skipped_rows_returns_zero_created(self, mock_cls):
        existing = make_product(name="Existing")
        conflict_row = mock_row()
        conflict_row.is_valid.side_effect = ProductConflict("name", "This name", existing)
        mock_cls.side_effect = [conflict_row]
        result = self.serializer.create({"file": [(2, {"a": "1"})]})
        self.assertEqual(result, {"created": 0, "skipped": 1})

        