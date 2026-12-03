from datetime import date, timedelta
from unittest import mock

from django.contrib.auth import get_user_model
from django.core.exceptions import ValidationError
from django.db import IntegrityError, transaction
from django.db.models import ProtectedError
from django.test import TestCase
from django.utils import timezone

from inventory.models import Batch, Product

def make_product(**overrides):
    data = {"name": "Paracetamol", "strength": "500mg", "price": "10.00"}
    data.update(overrides)
    return Product.objects.create(**data)


class BatchExpiryCleanTests(TestCase):
    def setUp(self):
        self.tracked_product = Product.objects.create(
            name="Paracetamol", strength="500mg", price="10.00", tracks_expiry=True
        )
        self.untracked_product = Product.objects.create(
            name="Hand Towel", price="5.00", tracks_expiry=False, is_pharma=False
        )
        self.future_date = timezone.localdate() + timedelta(days=365)

    def build_batch(self, product, expiry_date=None):
        return Batch(
            product=product,
            initial_qty=10,
            total_cost="100.00",
            expiry_date=expiry_date,
        )

    def test_tracked_product_without_expiry_date_raises(self):
        batch = self.build_batch(self.tracked_product)
        with self.assertRaises(ValidationError) as ctx:
            batch.full_clean()
        self.assertIn("expiry_date", ctx.exception.message_dict)

    def test_tracked_product_with_expiry_date_passes(self):
        batch = self.build_batch(self.tracked_product, self.future_date)
        batch.full_clean()

    def test_untracked_product_with_expiry_date_raises(self):
        batch = self.build_batch(self.untracked_product, self.future_date)
        with self.assertRaises(ValidationError) as ctx:
            batch.full_clean()
        self.assertIn("expiry_date", ctx.exception.message_dict)

    def test_untracked_product_without_expiry_date_passes(self):
        batch = self.build_batch(self.untracked_product)
        batch.full_clean()



class ProductUniquenessTests(TestCase):
    def test_duplicate_name_and_strength_raises(self):
        make_product()
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_product()

    def test_duplicates_after_normalisation_raise(self):
        make_product(name="Paracetamol", strength="500mg")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_product(name="  paracetamol ", strength="500 MG")

    def test_case_variant_names_rejected_by_lower_constraint(self):
        make_product(name="Paracetamol", strength="500mg")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_product(name="PARACETAMOL", strength="500mg")


class ProductFormattingTests(TestCase):
    def test_saved_with_proper_name_and_strength_formatting(self):
        product = make_product(name="paracetamol syrup", strength=" 125 MG ")
        product.refresh_from_db()
        self.assertEqual(product.name, "Paracetamol Syrup")
        self.assertEqual(product.strength, "125mg")

    def test_name_formatting_edge_cases(self):
        cases = [
            ("paracetamol", "Paracetamol"),
            ("  vitamin   c  ", "Vitamin C"),
            ("ABC syrup", "ABC Syrup"),
            ("paraCETAMOL tablets", "ParaCETAMOL Tablets"),
            ("cough\tsyrup", "Cough Syrup"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                product = Product.objects.create(name=raw, price="1.00")
                product.refresh_from_db()
                self.assertEqual(product.name, expected)

    def test_strength_formatting_edge_cases(self):
        cases = [
            (" 500 MG ", "500mg"),
            ("5 Mg / 5 Ml", "5mg/5ml"),
            ("", ""),
        ]
        for index, (raw, expected) in enumerate(cases):
            with self.subTest(raw=raw):
                product = Product.objects.create(
                    name=f"Item{index}", strength=raw, price="1.00"
                )
                product.refresh_from_db()
                self.assertEqual(product.strength, expected)


class ProductExpiryThresholdTests(TestCase):
    def test_threshold_none_when_not_tracking_expiry(self):
        for is_pharma in (True, False):
            with self.subTest(is_pharma=is_pharma):
                product = Product.objects.create(
                    name=f"Item {is_pharma}",
                    price="1.00",
                    tracks_expiry=False,
                    is_pharma=is_pharma,
                )
                self.assertIsNone(product.expiry_threshold)

    def test_threshold_90_when_pharma_and_tracks_expiry(self):
        product = make_product(is_pharma=True, tracks_expiry=True)
        product.refresh_from_db()
        self.assertEqual(product.expiry_threshold, 90)

    def test_threshold_7_when_non_pharma_and_tracks_expiry(self):
        product = make_product(is_pharma=False, tracks_expiry=True)
        product.refresh_from_db()
        self.assertEqual(product.expiry_threshold, 7)

    def test_threshold_recomputed_on_later_save(self):
        product = make_product(is_pharma=True, tracks_expiry=True)
        self.assertEqual(product.expiry_threshold, 90)

        product.is_pharma = False
        product.save()
        product.refresh_from_db()
        self.assertEqual(product.expiry_threshold, 7)

        product.tracks_expiry = False
        product.save()
        product.refresh_from_db()
        self.assertIsNone(product.expiry_threshold)

        product.tracks_expiry = True
        product.is_pharma = True
        product.save()
        product.refresh_from_db()
        self.assertEqual(product.expiry_threshold, 90)


class ProductPriceTests(TestCase):
    def test_minimum_price_accepted(self):
        Product(name="Paracetamol", price="0.01").full_clean()

    def test_zero_price_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            Product(name="Paracetamol", price="0").full_clean()
        self.assertIn("price", ctx.exception.message_dict)


class ProductSkuTests(TestCase):
    def test_generate_sku_retries_when_sku_already_exists(self):
        make_product(name="Existing", strength="", sku="SKU-AAAAAAAA")
        first = mock.Mock(hex="aaaaaaaa" + "0" * 24)
        second = mock.Mock(hex="bbbbbbbb" + "0" * 24)
        with mock.patch("inventory.models.uuid") as mocked_uuid:
            mocked_uuid.uuid4.side_effect = [first, second]
            product = make_product(name="New", strength="")
        self.assertEqual(product.sku, "SKU-BBBBBBBB")
        self.assertEqual(mocked_uuid.uuid4.call_count, 2)

    def test_same_manual_sku_raises_integrity_error(self):
        make_product(name="First", sku="DUP-1")
        with self.assertRaises(IntegrityError), transaction.atomic():
            make_product(name="Second", sku="DUP-1")

    def test_existing_sku_not_regenerated_on_resave(self):
        product = make_product()
        original = product.sku
        product.reorder_threshold = 25
        product.save()
        product.refresh_from_db()
        self.assertEqual(product.sku, original)

    def test_generated_sku_format_and_uniqueness(self):
        skus = [make_product(name=f"Item{i}", strength="").sku for i in range(5)]
        for sku in skus:
            with self.subTest(sku=sku):
                self.assertRegex(sku, r"^SKU-[0-9A-F]{8}$")
        self.assertEqual(len(set(skus)), len(skus))

    def test_supplied_sku_is_stripped_and_uppercased(self):
        product = make_product(sku="  abc-123  ")
        product.refresh_from_db()
        self.assertEqual(product.sku, "ABC-123")


class ProductDisplayTests(TestCase):
    def test_full_name_includes_strength(self):
        product = make_product()
        self.assertEqual(product.full_name, "Paracetamol 500mg")

    def test_full_name_has_no_trailing_space_when_strength_empty(self):
        product = make_product(name="Hand Towel", strength="")
        self.assertEqual(product.full_name, "Hand Towel")

    def test_str_equals_full_name(self):
        for strength in ("500mg", ""):
            with self.subTest(strength=strength):
                product = make_product(name=f"Item{strength}", strength=strength)
                self.assertEqual(str(product), product.full_name)


class ProductDefaultsTests(TestCase):
    def test_defaults(self):
        product = Product(name="Paracetamol", price="10.00")
        self.assertEqual(product.strength, "")
        self.assertEqual(product.reorder_threshold, 10)
        self.assertIsNone(product.expiry_threshold)
        self.assertEqual(product.category, Product.Category.OTHER)
        self.assertTrue(product.is_active)
        self.assertTrue(product.is_pharma)
        self.assertTrue(product.tracks_expiry)

    def test_expiry_threshold_is_90_after_first_save(self):
        product = Product(name="Paracetamol", price="10.00")
        product.save()
        self.assertEqual(product.expiry_threshold, 90)


class BatchTestBase(TestCase):
    @classmethod
    def setUpTestData(cls):
        cls.product = make_product()
        User = get_user_model()
        cls.requester = User.objects.create_user(email="requester@gmail.com", name="Requester", password="!SuperStrong1234")
        cls.canceller = User.objects.create_user(email="canceller@gmail.com", name="Canceller", password="!SuperStrong1234")
        cls.remover = User.objects.create_user(email="remover@gmail.com", name="Remover", password="!SuperStrong1234")
        cls.clearer = User.objects.create_user(email="clearer@gmail.com", name="Clearer", password="!SuperStrong1234")

    def make_batch(self, **overrides):
        data = {
            "product": self.product,
            "initial_qty": 10,
            "total_cost": "100.00",
            "expiry_date": timezone.localdate() + timedelta(days=365),
        }
        data.update(overrides)
        return Batch.objects.create(**data)

    def pending_batch(self, **overrides):
        batch = self.make_batch(**overrides)
        batch.request_removal(self.requester)
        return batch

    def removed_batch(self, **overrides):
        batch = self.pending_batch(**overrides)
        batch.mark_removed(self.remover)
        return batch

    def snapshot(self, batch, fields):
        return Batch.objects.filter(pk=batch.pk).values(*fields).get()


class BatchQuantityTests(BatchTestBase):
    def test_current_qty_greater_than_initial_raises(self):
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_batch(initial_qty=10, current_qty=11)

    def test_current_qty_equal_or_lesser_is_saved(self):
        for qty in (10, 5):
            with self.subTest(qty=qty):
                batch = self.make_batch(initial_qty=10, current_qty=qty)
                batch.refresh_from_db()
                self.assertEqual(batch.current_qty, qty)

    def test_current_qty_none_cannot_be_created(self):
        batch = self.make_batch(initial_qty=10, current_qty=None)
        batch.refresh_from_db()
        self.assertIsNotNone(batch.current_qty)
        self.assertEqual(batch.current_qty, 10)

    def test_current_qty_defaults_to_initial_qty(self):
        batch = self.make_batch(initial_qty=25)
        batch.refresh_from_db()
        self.assertEqual(batch.current_qty, 25)

    def test_explicit_current_qty_is_not_overwritten(self):
        for qty in (0, 4):
            with self.subTest(qty=qty):
                batch = self.make_batch(initial_qty=10, current_qty=qty)
                batch.refresh_from_db()
                self.assertEqual(batch.current_qty, qty)

    def test_later_saves_do_not_reset_current_qty(self):
        batch = self.make_batch(initial_qty=10)
        batch.current_qty = 3
        batch.save()
        batch.save()
        batch.refresh_from_db()
        self.assertEqual(batch.current_qty, 3)
        fresh = Batch.objects.get(pk=batch.pk)
        fresh.save()
        fresh.refresh_from_db()
        self.assertEqual(fresh.current_qty, 3)

    def test_always_created_with_current_qty_equal_to_initial_qty(self):
        for initial in (1, 25, 500):
            with self.subTest(initial=initial):
                batch = self.make_batch(initial_qty=initial)
                self.assertEqual(batch.current_qty, initial)


class BatchExpiringSoonTests(BatchTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.untracked_product = Product.objects.create(
            name="Hand Towel", price="5.00", tracks_expiry=False, is_pharma=False
        )

    def build(self, product, expiry_date):
        return Batch(
            product=product,
            initial_qty=10,
            total_cost="100.00",
            expiry_date=expiry_date,
        )

    def test_false_when_expiry_date_is_none(self):
        self.assertFalse(self.build(self.product, None).expiring_soon)

    def test_false_when_expiry_threshold_is_none(self):
        today = timezone.localdate()
        batch = self.build(self.untracked_product, today + timedelta(days=1))
        self.assertFalse(batch.expiring_soon)

    def test_true_at_exactly_the_threshold_and_beyond(self):
        threshold = self.product.expiry_threshold
        today = timezone.localdate()
        for days in (threshold, threshold - 1, 30, 1, 0):
            with self.subTest(days=days):
                batch = self.build(self.product, today + timedelta(days=days))
                self.assertTrue(batch.expiring_soon)

    def test_true_when_already_expired(self):
        today = timezone.localdate()
        for days in (-1, -30, -365):
            with self.subTest(days=days):
                batch = self.build(self.product, today + timedelta(days=days))
                self.assertTrue(batch.expiring_soon)


class BatchBatchCodeTests(BatchTestBase):
    def test_duplicate_product_and_batch_code_raises(self):
        self.make_batch(batch_code="LOT-001")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_batch(batch_code="LOT-001")

    def test_duplicate_after_normalisation_raises(self):
        self.make_batch(batch_code="LOT-001")
        with self.assertRaises(IntegrityError), transaction.atomic():
            self.make_batch(batch_code="  lot-001 ")

    def test_batch_code_always_saved_normalised(self):
        cases = [
            (" lot-001 ", "LOT-001"),
            ("lot 002", "LOT 002"),
            ("Lot-003", "LOT-003"),
        ]
        for raw, expected in cases:
            with self.subTest(raw=raw):
                batch = self.make_batch(batch_code=raw)
                batch.refresh_from_db()
                self.assertEqual(batch.batch_code, expected)

    def test_full_name_without_code_uses_product_and_received_date(self):
        batch = self.make_batch(received_date=date(2026, 1, 15))
        self.assertEqual(batch.full_name, "Paracetamol 500mg 2026-01-15")


class BatchStatusMethodTests(BatchTestBase):
    @classmethod
    def setUpTestData(cls):
        super().setUpTestData()
        cls.stamp = timezone.now() - timedelta(days=1)

    def test_request_removal_sets_status_and_audit_data(self):
        batch = self.make_batch()
        before = timezone.now()
        batch.request_removal(self.requester)
        after = timezone.now()
        batch.refresh_from_db()
        self.assertEqual(batch.status, Batch.Status.PENDING_REMOVAL)
        self.assertEqual(batch.removal_requested_by, self.requester)
        self.assertGreaterEqual(batch.removal_requested_at, before)
        self.assertLessEqual(batch.removal_requested_at, after)
        self.assertIsNone(batch.removal_cancelled_by)
        self.assertIsNone(batch.removal_cancelled_at)

    def test_request_removal_after_cancellation_clears_cancellation_fields(self):
        batch = self.pending_batch()
        batch.cancel_removal(self.canceller)
        batch.request_removal(self.requester)
        batch.refresh_from_db()
        self.assertEqual(batch.status, Batch.Status.PENDING_REMOVAL)
        self.assertIsNone(batch.removal_cancelled_by)
        self.assertIsNone(batch.removal_cancelled_at)

    def test_mark_removed_sets_status_and_audit_data(self):
        batch = self.pending_batch()
        before = timezone.now()
        batch.mark_removed(self.remover)
        after = timezone.now()
        batch.refresh_from_db()
        self.assertEqual(batch.status, Batch.Status.REMOVED)
        self.assertEqual(batch.removed_by, self.remover)
        self.assertGreaterEqual(batch.removed_at, before)
        self.assertLessEqual(batch.removed_at, after)

    def test_mark_cleared_sets_status_and_audit_data(self):
        batch = self.removed_batch()
        before = timezone.now()
        batch.mark_cleared(self.clearer)
        after = timezone.now()
        batch.refresh_from_db()
        self.assertEqual(batch.status, Batch.Status.CLEARED)
        self.assertEqual(batch.cleared_by, self.clearer)
        self.assertGreaterEqual(batch.cleared_at, before)
        self.assertLessEqual(batch.cleared_at, after)

    def test_request_removal_persists_and_leaves_other_audit_fields_untouched(self):
        batch = self.make_batch()
        Batch.objects.filter(pk=batch.pk).update(
            removed_by=self.remover,
            removed_at=self.stamp,
            cleared_by=self.clearer,
            cleared_at=self.stamp,
        )
        batch.refresh_from_db()
        untouched = ["removed_by", "removed_at", "cleared_by", "cleared_at"]
        before = self.snapshot(batch, untouched)
        batch.request_removal(self.requester)
        self.assertEqual(Batch.objects.get(pk=batch.pk).status, Batch.Status.PENDING_REMOVAL)
        self.assertEqual(self.snapshot(batch, untouched), before)

    def test_cancel_removal_persists_and_leaves_other_audit_fields_untouched(self):
        batch = self.pending_batch()
        Batch.objects.filter(pk=batch.pk).update(
            removed_by=self.remover,
            removed_at=self.stamp,
            cleared_by=self.clearer,
            cleared_at=self.stamp,
        )
        batch.refresh_from_db()
        untouched = [
            "removal_requested_by",
            "removal_requested_at",
            "removed_by",
            "removed_at",
            "cleared_by",
            "cleared_at",
        ]
        before = self.snapshot(batch, untouched)
        batch.cancel_removal(self.canceller)
        fresh = Batch.objects.get(pk=batch.pk)
        self.assertEqual(fresh.status, Batch.Status.ACTIVE)
        self.assertEqual(fresh.removal_cancelled_by, self.canceller)
        self.assertIsNotNone(fresh.removal_cancelled_at)
        self.assertEqual(self.snapshot(batch, untouched), before)

    def test_mark_removed_persists_and_leaves_other_audit_fields_untouched(self):
        batch = self.pending_batch()
        Batch.objects.filter(pk=batch.pk).update(
            removal_cancelled_by=self.canceller,
            removal_cancelled_at=self.stamp,
            cleared_by=self.clearer,
            cleared_at=self.stamp,
        )
        batch.refresh_from_db()
        untouched = [
            "removal_requested_by",
            "removal_requested_at",
            "removal_cancelled_by",
            "removal_cancelled_at",
            "cleared_by",
            "cleared_at",
        ]
        before = self.snapshot(batch, untouched)
        batch.mark_removed(self.remover)
        self.assertEqual(Batch.objects.get(pk=batch.pk).status, Batch.Status.REMOVED)
        self.assertEqual(self.snapshot(batch, untouched), before)

    def test_mark_cleared_persists_and_leaves_other_audit_fields_untouched(self):
        batch = self.removed_batch()
        Batch.objects.filter(pk=batch.pk).update(
            removal_cancelled_by=self.canceller,
            removal_cancelled_at=self.stamp,
        )
        batch.refresh_from_db()
        untouched = [
            "removal_requested_by",
            "removal_requested_at",
            "removal_cancelled_by",
            "removal_cancelled_at",
            "removed_by",
            "removed_at",
        ]
        before = self.snapshot(batch, untouched)
        batch.mark_cleared(self.clearer)
        self.assertEqual(Batch.objects.get(pk=batch.pk).status, Batch.Status.CLEARED)
        self.assertEqual(self.snapshot(batch, untouched), before)

    def test_mark_cleared_sets_current_qty_to_zero(self):
        batch = self.removed_batch(initial_qty=10)
        batch.mark_cleared(self.clearer)
        batch.refresh_from_db()
        self.assertEqual(batch.current_qty, 0)

    def test_mark_removed_does_not_change_current_qty(self):
        batch = self.pending_batch(initial_qty=10, current_qty=6)
        batch.mark_removed(self.remover)
        batch.refresh_from_db()
        self.assertEqual(batch.current_qty, 6)


class BatchRelationTests(BatchTestBase):
    def test_deleting_product_with_batches_raises_protected_error(self):
        self.make_batch()
        with self.assertRaises(ProtectedError):
            self.product.delete()

    def test_deleting_user_nulls_audit_fks_and_keeps_batch(self):
        user = get_user_model().objects.create_user(email="random@gmail.com", name="Random", password="!SuperStrong1234")
        batch = self.make_batch()
        Batch.objects.filter(pk=batch.pk).update(
            removal_requested_by=user,
            removal_cancelled_by=user,
            removed_by=user,
            cleared_by=user,
        )
        user.delete()
        self.assertTrue(Batch.objects.filter(pk=batch.pk).exists())
        batch.refresh_from_db()
        self.assertIsNone(batch.removal_requested_by)
        self.assertIsNone(batch.removal_cancelled_by)
        self.assertIsNone(batch.removed_by)
        self.assertIsNone(batch.cleared_by)

    def test_related_name_batches_reverse_relation(self):
        first = self.make_batch()
        second = self.make_batch(batch_code="LOT-002")
        self.assertCountEqual(self.product.batches.all(), [first, second])


class BatchCostAndCleanTests(BatchTestBase):
    def build(self, total_cost):
        return Batch(
            product=self.product,
            initial_qty=10,
            total_cost=total_cost,
            expiry_date=timezone.localdate() + timedelta(days=365),
        )

    def test_minimum_total_cost_accepted(self):
        self.build("0.01").full_clean()

    def test_zero_total_cost_rejected(self):
        with self.assertRaises(ValidationError) as ctx:
            self.build("0").full_clean()
        self.assertIn("total_cost", ctx.exception.message_dict)

    def test_clean_does_not_crash_without_product(self):
        self.assertIsNone(Batch().clean())


class BatchDefaultsTests(BatchTestBase):
    def test_defaults(self):
        batch = Batch(product=self.product, initial_qty=10, total_cost="100.00")
        self.assertEqual(batch.batch_code, "")
        self.assertIsNone(batch.current_qty)
        self.assertEqual(batch.received_date, timezone.localdate())
        self.assertIsNone(batch.expiry_date)
        self.assertEqual(batch.status, Batch.Status.ACTIVE)
        self.assertIsNone(batch.removal_requested_by)
        self.assertIsNone(batch.removal_requested_at)
        self.assertIsNone(batch.removal_cancelled_by)
        self.assertIsNone(batch.removal_cancelled_at)
        self.assertIsNone(batch.removed_by)
        self.assertIsNone(batch.removed_at)
        self.assertIsNone(batch.cleared_by)
        self.assertIsNone(batch.cleared_at)

    def test_current_qty_set_on_first_save(self):
        batch = Batch(
            product=self.product,
            initial_qty=10,
            total_cost="100.00",
            expiry_date=timezone.localdate() + timedelta(days=365),
        )
        self.assertIsNone(batch.current_qty)
        batch.save()
        self.assertEqual(batch.current_qty, 10)