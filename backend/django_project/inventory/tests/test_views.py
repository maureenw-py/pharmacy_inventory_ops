import io
import itertools
import shutil
import tempfile
from datetime import date, timedelta
from decimal import Decimal
from unittest.mock import patch

from django.contrib.auth import get_user_model
from django.core.files.uploadedfile import SimpleUploadedFile
from django.db import IntegrityError
from django.test import TestCase, override_settings
from django.urls import reverse
from PIL import Image
from rest_framework import status
from rest_framework.request import Request
from rest_framework.test import APIClient, APIRequestFactory

from inventory.models import Batch, Product
from inventory.serializers import ProductDetailSerializer
from inventory.views import (
    InventoryListView,
    get_product_by_barcode,
    get_product_by_id,
    sellable_batches_queryset,
)

TODAY = date(2026, 6, 15)
_counter = itertools.count(1)


def make_product(**kwargs):
    n = next(_counter)
    defaults = {"name": f"Product{n}", "price": Decimal("10.00")}
    defaults.update(kwargs)
    return Product.objects.create(**defaults)


def make_batch(product, **kwargs):
    defaults = {
        "product": product,
        "initial_qty": 10,
        "total_cost": Decimal("100.00"),
        "expiry_date": TODAY + timedelta(days=30),
    }
    defaults.update(kwargs)
    return Batch.objects.create(**defaults)

def png_file(name="test.png"):
    buffer = io.BytesIO()
    Image.new("RGB", (2, 2), "red").save(buffer, format="PNG")
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="image/png")


def expected_detail(product):
    request = Request(APIRequestFactory().get("/"))
    return ProductDetailSerializer(
        get_product_by_id(product.pk), context={"request": request}
    ).data


class FrozenTodayMixin:
    def setUp(self):
        super().setUp()
        patcher = patch("inventory.views.timezone.localdate", return_value=TODAY)
        patcher.start()
        self.addCleanup(patcher.stop)


class SellableBatchesQuerysetTests(FrozenTodayMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.product = make_product()

    def test_includes_active_batch_with_future_expiry(self):
        batch = make_batch(self.product, expiry_date=TODAY + timedelta(days=1))
        self.assertIn(batch, sellable_batches_queryset())

    def test_includes_active_batch_without_expiry(self):
        batch = make_batch(self.product, expiry_date=None)
        self.assertIn(batch, sellable_batches_queryset())

    def test_includes_batch_expiring_today(self):
        batch = make_batch(self.product, expiry_date=TODAY)
        self.assertIn(batch, sellable_batches_queryset())

    def test_excludes_batch_expired_yesterday(self):
        batch = make_batch(self.product, expiry_date=TODAY - timedelta(days=1))
        self.assertNotIn(batch, sellable_batches_queryset())

    def test_excludes_non_active_statuses(self):
        for status in (
            Batch.Status.PENDING_REMOVAL,
            Batch.Status.REMOVED,
            Batch.Status.CLEARED,
        ):
            with self.subTest(status=status):
                batch = make_batch(self.product, status=status)
                self.assertNotIn(batch, sellable_batches_queryset())

    def test_orders_by_expiry_ascending_with_nulls_last(self):
        later = make_batch(self.product, expiry_date=TODAY + timedelta(days=10))
        no_expiry = make_batch(self.product, expiry_date=None)
        sooner = make_batch(self.product, expiry_date=TODAY + timedelta(days=1))
        self.assertEqual(
            list(sellable_batches_queryset()), [sooner, later, no_expiry]
        )

    def test_includes_active_batch_with_zero_quantity(self):
        batch = make_batch(self.product, current_qty=0)
        self.assertIn(batch, sellable_batches_queryset())


class GetProductByBarcodeTests(FrozenTodayMixin, TestCase):
    def test_returns_product_with_only_sellable_batches(self):
        product = make_product(barcode="111")
        good = make_batch(product)
        make_batch(product, expiry_date=TODAY - timedelta(days=1))
        make_batch(product, status=Batch.Status.REMOVED)
        result = get_product_by_barcode("111")
        self.assertEqual(result, product)
        self.assertEqual(result.sellable_batches, [good])

    def test_returns_none_for_unknown_barcode(self):
        make_product(barcode="111")
        self.assertIsNone(get_product_by_barcode("999"))

    def test_returns_none_for_inactive_product(self):
        make_product(barcode="111", is_active=False)
        self.assertIsNone(get_product_by_barcode("111"))

    def test_sellable_batches_empty_when_all_expired(self):
        product = make_product(barcode="111")
        make_batch(product, expiry_date=TODAY - timedelta(days=1))
        self.assertEqual(get_product_by_barcode("111").sellable_batches, [])


class GetProductByIdTests(FrozenTodayMixin, TestCase):
    def test_returns_product_with_sellable_batches(self):
        product = make_product()
        good = make_batch(product)
        make_batch(product, expiry_date=TODAY - timedelta(days=1))
        result = get_product_by_id(product.pk)
        self.assertEqual(result, product)
        self.assertEqual(result.sellable_batches, [good])

    def test_raises_for_missing_id(self):
        with self.assertRaises(Product.DoesNotExist):
            get_product_by_id(999999)

    def test_returns_inactive_product(self):
        product = make_product(is_active=False)
        self.assertEqual(get_product_by_id(product.pk), product)


class InventoryListViewTests(TestCase):
    def run_view(self, params=None, filtered=False):
        request = APIRequestFactory().get("/list/", params or {})
        view = InventoryListView()
        view.request = Request(request)
        view.format_kwarg = None
        queryset = view.get_queryset()
        if filtered:
            queryset = view.filter_queryset(queryset)
        return queryset

    def ids(self, params=None, filtered=False):
        return [p.id for p in self.run_view(params, filtered)]

    def test_excludes_inactive_products(self):
        active = make_product()
        make_product(is_active=False)
        self.assertEqual(self.ids(), [active.id])

    def test_total_qty_sums_only_active_batches_with_stock(self):
        product = make_product()
        make_batch(product, initial_qty=10, current_qty=4)
        make_batch(product, initial_qty=10, current_qty=6)
        result = self.run_view().get(pk=product.pk)
        self.assertEqual(result.total_qty, 10)
        self.assertEqual(result.batch_count, 2)

    def test_ignores_inactive_and_zero_qty_batches_in_aggregates(self):
        product = make_product()
        make_batch(product, current_qty=5, expiry_date=TODAY + timedelta(days=20))
        make_batch(
            product,
            current_qty=7,
            status=Batch.Status.REMOVED,
            expiry_date=TODAY + timedelta(days=1),
        )
        make_batch(product, current_qty=0, expiry_date=TODAY + timedelta(days=2))
        result = self.run_view().get(pk=product.pk)
        self.assertEqual(result.total_qty, 5)
        self.assertEqual(result.batch_count, 1)
        self.assertEqual(result.earliest_expiry, TODAY + timedelta(days=20))

    def test_product_without_batches_has_zero_totals_and_null_expiry(self):
        product = make_product()
        result = self.run_view().get(pk=product.pk)
        self.assertEqual(result.total_qty, 0)
        self.assertEqual(result.batch_count, 0)
        self.assertIsNone(result.earliest_expiry)

    def test_is_low_stock_when_below_threshold(self):
        product = make_product(reorder_threshold=10)
        make_batch(product, current_qty=9)
        self.assertTrue(self.run_view().get(pk=product.pk).is_low_stock)

    def test_is_not_low_stock_at_threshold(self):
        product = make_product(reorder_threshold=10)
        make_batch(product, current_qty=10)
        self.assertFalse(self.run_view().get(pk=product.pk).is_low_stock)

    def test_product_without_batches_is_low_stock(self):
        product = make_product(reorder_threshold=10)
        self.assertTrue(self.run_view().get(pk=product.pk).is_low_stock)

    def test_inventory_batches_prefetch_only_stocked_active_batches(self):
        product = make_product()
        good = make_batch(product, current_qty=5)
        make_batch(product, current_qty=0)
        make_batch(product, current_qty=5, status=Batch.Status.REMOVED)
        result = self.run_view().get(pk=product.pk)
        self.assertEqual(result.inventory_batches, [good])

    def test_filters_by_category(self):
        otc = make_product(category=Product.Category.OTC)
        make_product(category=Product.Category.PRESCRIPTION)
        self.assertEqual(self.ids({"category": "otc"}), [otc.id])

    def test_unknown_category_returns_nothing(self):
        make_product(category=Product.Category.OTC)
        self.assertEqual(self.ids({"category": "nonexistent"}), [])

    def low_stock_fixture(self):
        low = make_product(reorder_threshold=10)
        make_batch(low, current_qty=5)
        ok = make_product(reorder_threshold=10)
        make_batch(ok, current_qty=10)
        empty = make_product(reorder_threshold=10)
        return low, ok, empty

    def test_low_stock_true_returns_only_low_stock(self):
        low, ok, empty = self.low_stock_fixture()
        self.assertCountEqual(self.ids({"low_stock": "true"}), [low.id, empty.id])

    def test_low_stock_false_returns_only_sufficiently_stocked(self):
        low, ok, empty = self.low_stock_fixture()
        self.assertEqual(self.ids({"low_stock": "false"}), [ok.id])

    def test_low_stock_is_case_insensitive(self):
        low, ok, empty = self.low_stock_fixture()
        self.assertCountEqual(self.ids({"low_stock": "TRUE"}), [low.id, empty.id])

    def test_junk_low_stock_value_is_treated_as_false(self):
        low, ok, empty = self.low_stock_fixture()
        self.assertEqual(self.ids({"low_stock": "abc"}), [ok.id])

    def test_combined_category_and_low_stock_filters(self):
        otc_low = make_product(category=Product.Category.OTC, reorder_threshold=10)
        make_batch(otc_low, current_qty=1)
        otc_ok = make_product(category=Product.Category.OTC, reorder_threshold=10)
        make_batch(otc_ok, current_qty=10)
        rx_low = make_product(category=Product.Category.PRESCRIPTION, reorder_threshold=10)
        make_batch(rx_low, current_qty=1)
        self.assertEqual(
            self.ids({"category": "otc", "low_stock": "true"}), [otc_low.id]
        )

    def test_search_matches_name_and_sku(self):
        by_name = make_product(name="Paracetamol")
        by_sku = make_product(name="Ibuprofen", sku="ZXQ123")
        make_product(name="Amoxicillin")
        self.assertEqual(self.ids({"search": "parac"}, filtered=True), [by_name.id])
        self.assertEqual(self.ids({"search": "zxq"}, filtered=True), [by_sku.id])

    def test_orders_by_total_qty(self):
        small = make_product()
        make_batch(small, current_qty=5)
        large = make_product()
        make_batch(large, current_qty=10)
        self.assertEqual(
            self.ids({"ordering": "total_qty"}, filtered=True), [small.id, large.id]
        )
        self.assertEqual(
            self.ids({"ordering": "-total_qty"}, filtered=True), [large.id, small.id]
        )

    def test_orders_by_earliest_expiry_descending(self):
        soon = make_product()
        make_batch(soon, expiry_date=TODAY + timedelta(days=5))
        late = make_product()
        make_batch(late, expiry_date=TODAY + timedelta(days=50))
        self.assertEqual(
            self.ids({"ordering": "-earliest_expiry"}, filtered=True),
            [late.id, soon.id],
        )

    def test_default_ordering_is_name_then_strength(self):
        b = make_product(name="Bbb", strength="10mg")
        a_high = make_product(name="Aaa", strength="20mg")
        a_low = make_product(name="Aaa", strength="10mg")
        self.assertEqual(self.ids(filtered=True), [a_low.id, a_high.id, b.id])

    def test_invalid_ordering_field_falls_back_to_default(self):
        b = make_product(name="Bbb")
        a = make_product(name="Aaa")
        self.assertEqual(
            self.ids({"ordering": "barcode"}, filtered=True), [a.id, b.id]
        )


class ProductBarcodeLookupViewTests(FrozenTodayMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(user=get_user_model()())
        self.url = reverse("product-barcode-lookup")

    @patch("inventory.views.ProductDetailSerializer")
    def test_valid_barcode_returns_200_with_serialized_product(self, serializer_cls):
        serializer_cls.return_value.data = {"ok": True}
        product = make_product(barcode="111")
        response = self.client.get(self.url, {"code": "111"})
        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.data, {"ok": True})
        self.assertEqual(serializer_cls.call_args.args[0], product)

    @patch("inventory.views.ProductDetailSerializer")
    def test_expired_batches_are_not_passed_to_serializer(self, serializer_cls):
        serializer_cls.return_value.data = {}
        product = make_product(barcode="111")
        good = make_batch(product)
        make_batch(product, expiry_date=TODAY - timedelta(days=1))
        self.client.get(self.url, {"code": "111"})
        self.assertEqual(serializer_cls.call_args.args[0].sellable_batches, [good])

    def test_missing_blank_or_too_long_code_returns_400(self):
        cases = {"missing": {}, "blank": {"code": ""}, "too_long": {"code": "x" * 121}}
        for name, params in cases.items():
            with self.subTest(case=name):
                response = self.client.get(self.url, params)
                self.assertEqual(response.status_code, 400)
                self.assertEqual(
                    response.data, {"message": "A valid barcode is required."}
                )

    def test_unknown_barcode_returns_404(self):
        response = self.client.get(self.url, {"code": "999"})
        self.assertEqual(response.status_code, 404)
        self.assertEqual(
            response.data, {"message": "No product found for this barcode."}
        )

    def test_inactive_product_returns_404(self):
        make_product(barcode="111", is_active=False)
        response = self.client.get(self.url, {"code": "111"})
        self.assertEqual(response.status_code, 404)


class ProductCreateViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=get_user_model()())
        self.url = reverse("product-create")

    @patch("inventory.views.ProductCreateSerializer")
    def test_valid_data_returns_201_with_detail(self, serializer_cls):
        product = make_product()
        serializer_cls.return_value.is_valid.return_value = True
        serializer_cls.return_value.save.return_value = product
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 201)
        serializer_cls.return_value.save.assert_called_once()

    @patch("inventory.views.ProductCreateSerializer")
    def test_invalid_data_returns_400_with_errors_and_does_not_save(self, serializer_cls):
        serializer_cls.return_value.is_valid.return_value = False
        serializer_cls.return_value.errors = {"name": ["This field is required."]}
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data["message"], "Invalid product data.")
        self.assertEqual(response.data["errors"], {"name": ["This field is required."]})
        serializer_cls.return_value.save.assert_not_called()

    @patch("inventory.views.ProductCreateSerializer")
    def test_integrity_error_returns_409(self, serializer_cls):
        serializer_cls.return_value.is_valid.return_value = True
        serializer_cls.return_value.save.side_effect = IntegrityError
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, 409)
        self.assertEqual(
            response.data,
            {"message": "A product with these details already exists."},
        )


class ProductReactivateViewTests(TestCase):
    def setUp(self):
        self.client = APIClient()
        self.client.force_authenticate(user=get_user_model()())

    def url(self, pk):
        return reverse("product-reactivate", kwargs={"pk": pk})

    def test_inactive_product_is_reactivated(self):
        product = make_product(is_active=False)
        response = self.client.post(self.url(product.pk))
        self.assertEqual(response.status_code, 200)
        product.refresh_from_db()
        self.assertTrue(product.is_active)

    def test_already_active_product_returns_400(self):
        product = make_product(is_active=True)
        response = self.client.post(self.url(product.pk))
        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.data, {"message": "This product is already active."})

    def test_unknown_pk_returns_404(self):
        response = self.client.post(self.url(999999))
        self.assertEqual(response.status_code, 404)


class UnauthenticatedAccessTests(TestCase):
    def test_all_views_reject_unauthenticated_requests(self):
        client = APIClient()
        cases = [
            ("get", reverse("inventory-list")),
            ("get", reverse("product-barcode-lookup")),
            ("post", reverse("product-create")),
            ("post", reverse("product-reactivate", kwargs={"pk": 1})),
        ]
        for method, url in cases:
            with self.subTest(method=method, url=url):
                response = getattr(client, method)(url)
                self.assertIn(response.status_code, (401, 403))


class AuthenticatedAPITestCase(FrozenTodayMixin, TestCase):
    def setUp(self):
        super().setUp()
        self.client = APIClient()
        self.client.force_authenticate(user=get_user_model()())


class UnauthenticatedAccessTests(TestCase):
    def test_all_endpoints_reject_unauthenticated_requests(self):
        product = make_product()
        client = APIClient()
        cases = [
            ("get", reverse("product-barcode-lookup")),
            ("post", reverse("product-create")),
            ("post", reverse("product-reactivate", args=[product.pk])),
            ("post", reverse("product-image", args=[product.pk])),
            ("delete", reverse("product-image", args=[product.pk])),
            ("post", reverse("batch-create", args=[product.pk])),
            ("get", reverse("product-detail", args=[product.pk])),
            ("patch", reverse("product-detail", args=[product.pk])),
            ("delete", reverse("product-detail", args=[product.pk])),
            ("post", reverse("product-bulk-delete")),
            ("post", reverse("product-bulk-category")),
            ("post", reverse("product-import")),
        ]
        for method, url in cases:
            with self.subTest(method=method, url=url):
                response = getattr(client, method)(url)
                self.assertIn(
                    response.status_code,
                    (status.HTTP_401_UNAUTHORIZED, status.HTTP_403_FORBIDDEN),
                )


class ProductBarcodeLookupViewTests(AuthenticatedAPITestCase):
    url = reverse("product-barcode-lookup")

    def test_returns_product_with_only_sellable_batches(self):
        product = make_product(barcode="111")
        make_batch(product)
        make_batch(product, expiry_date=TODAY - timedelta(days=1))
        make_batch(product, status=Batch.Status.REMOVED)
        response = self.client.get(self.url, {"code": "111"})
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, expected_detail(product))

    def test_missing_code_returns_400(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_blank_code_returns_400(self):
        response = self.client.get(self.url, {"code": ""})
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_unknown_barcode_returns_404(self):
        make_product(barcode="111")
        response = self.client.get(self.url, {"code": "999"})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_inactive_product_returns_404(self):
        make_product(barcode="111", is_active=False)
        response = self.client.get(self.url, {"code": "111"})
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)


class ProductCreateViewTests(AuthenticatedAPITestCase):
    url = reverse("product-create")

    def payload(self, **kwargs):
        data = {
            "name": "Paracetamol",
            "price": "5.00",
            "category": Product.Category.OTC.value,
        }
        data.update(kwargs)
        return data

    def test_valid_payload_creates_product(self):
        response = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        product = Product.objects.get(name="Paracetamol")
        self.assertEqual(response.data, expected_detail(product))

    def test_valid_payload_with_batch_creates_batch(self):
        batch = {
            "initial_qty": 10,
            "total_cost": "100.00",
            "expiry_date": (TODAY + timedelta(days=30)).isoformat(),
        }
        response = self.client.post(
            self.url, self.payload(batch=batch), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        product = Product.objects.get(name="Paracetamol")
        self.assertEqual(product.batches.count(), 1)

    def test_missing_name_returns_400_and_creates_nothing(self):
        data = self.payload()
        del data["name"]
        response = self.client.post(self.url, data, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertIn("errors", response.data)
        self.assertEqual(Product.objects.count(), 0)

    def test_invalid_price_returns_400(self):
        response = self.client.post(
            self.url, self.payload(price="abc"), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(Product.objects.count(), 0)

    def test_integrity_error_returns_409(self):
        with patch(
            "inventory.views.ProductCreateSerializer.save",
            side_effect=IntegrityError,
        ):
            response = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        self.assertEqual(Product.objects.count(), 0)


class ProductReactivateViewTests(AuthenticatedAPITestCase):
    def test_reactivates_inactive_product(self):
        product = make_product(is_active=False)
        response = self.client.post(reverse("product-reactivate", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertTrue(product.is_active)
        self.assertEqual(response.data, expected_detail(product))

    def test_already_active_returns_400(self):
        product = make_product()
        response = self.client.post(reverse("product-reactivate", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProductImageViewTests(AuthenticatedAPITestCase):
    def setUp(self):
        super().setUp()
        self.media_root = tempfile.mkdtemp()
        override = override_settings(MEDIA_ROOT=self.media_root)
        override.enable()
        self.addCleanup(override.disable)
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        self.product = make_product()
        self.url = reverse("product-image", args=[self.product.pk])

    def test_post_saves_image(self):
        response = self.client.post(self.url, {"image": png_file()}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertTrue(self.product.image)
        self.assertTrue(self.product.image.storage.exists(self.product.image.name))
        self.assertEqual(response.data, expected_detail(self.product))

    def test_post_replacement_deletes_old_file(self):
        self.client.post(self.url, {"image": png_file("old.png")}, format="multipart")
        self.product.refresh_from_db()
        old_name = self.product.image.name
        self.client.post(self.url, {"image": png_file("new.png")}, format="multipart")
        self.product.refresh_from_db()
        self.assertNotEqual(self.product.image.name, old_name)
        self.assertFalse(self.product.image.storage.exists(old_name))
        self.assertTrue(self.product.image.storage.exists(self.product.image.name))

    def test_post_non_image_returns_400_and_keeps_existing_image(self):
        self.client.post(self.url, {"image": png_file("old.png")}, format="multipart")
        self.product.refresh_from_db()
        old_name = self.product.image.name
        bad = SimpleUploadedFile("bad.txt", b"not an image", content_type="text/plain")
        response = self.client.post(self.url, {"image": bad}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.product.refresh_from_db()
        self.assertEqual(self.product.image.name, old_name)
        self.assertTrue(self.product.image.storage.exists(old_name))

    def test_post_without_file_returns_400(self):
        response = self.client.post(self.url, {}, format="multipart")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_delete_removes_image_file_and_clears_field(self):
        self.client.post(self.url, {"image": png_file()}, format="multipart")
        self.product.refresh_from_db()
        name = self.product.image.name
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.product.refresh_from_db()
        self.assertFalse(self.product.image)
        self.assertFalse(self.product.image.storage.exists(name))

    def test_delete_without_image_returns_200(self):
        response = self.client.delete(self.url)
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, expected_detail(self.product))


class BatchCreateViewTests(AuthenticatedAPITestCase):
    def setUp(self):
        super().setUp()
        self.product = make_product()
        self.url = reverse("batch-create", args=[self.product.pk])

    def payload(self, **kwargs):
        data = {
            "initial_qty": 10,
            "total_cost": "100.00",
            "expiry_date": (TODAY + timedelta(days=30)).isoformat(),
        }
        data.update(kwargs)
        return data

    def test_valid_payload_creates_batch_for_product(self):
        response = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)
        self.assertEqual(self.product.batches.count(), 1)
        self.assertEqual(response.data, expected_detail(self.product))

    def test_inactive_product_returns_400(self):
        self.product.is_active = False
        self.product.save(update_fields=["is_active"])
        response = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.product.batches.count(), 0)

    def test_duplicate_batch_code_for_same_product_returns_400(self):
        make_batch(self.product, batch_code="B1")
        response = self.client.post(
            self.url, self.payload(batch_code="B1"), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        self.assertEqual(self.product.batches.count(), 1)

    def test_same_batch_code_on_different_product_is_allowed(self):
        other = make_product()
        make_batch(other, batch_code="B1")
        response = self.client.post(
            self.url, self.payload(batch_code="B1"), format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_201_CREATED)

    def test_integrity_error_returns_409(self):
        with patch(
            "inventory.views.BatchCreateSerializer.save",
            side_effect=IntegrityError,
        ):
            response = self.client.post(self.url, self.payload(), format="json")
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)


class ProductDetailViewTests(AuthenticatedAPITestCase):
    def test_get_returns_only_sellable_batches(self):
        product = make_product()
        make_batch(product)
        make_batch(product, expiry_date=TODAY - timedelta(days=1))
        response = self.client.get(reverse("product-detail", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, expected_detail(product))

    def test_get_missing_product_returns_404(self):
        client = APIClient(raise_request_exception=False)
        client.force_authenticate(user=get_user_model()())
        response = client.get(reverse("product-detail", args=[999999]))
        self.assertEqual(response.status_code, status.HTTP_404_NOT_FOUND)

    def test_get_returns_inactive_product(self):
        product = make_product(is_active=False)
        response = self.client.get(reverse("product-detail", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_200_OK)

    def test_patch_updates_only_sent_fields(self):
        product = make_product(name="Original", price=Decimal("10.00"))
        response = self.client.patch(
            reverse("product-detail", args=[product.pk]),
            {"price": "12.50"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal("12.50"))
        self.assertEqual(product.name, "Original")

    def test_patch_inactive_product_returns_400_and_leaves_it_unchanged(self):
        product = make_product(price=Decimal("10.00"), is_active=False)
        response = self.client.patch(
            reverse("product-detail", args=[product.pk]),
            {"price": "12.50"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal("10.00"))

    def test_patch_invalid_data_returns_400(self):
        product = make_product(price=Decimal("10.00"))
        response = self.client.patch(
            reverse("product-detail", args=[product.pk]),
            {"price": "abc"},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        product.refresh_from_db()
        self.assertEqual(product.price, Decimal("10.00"))

    def test_patch_integrity_error_returns_409(self):
        product = make_product()
        with patch(
            "inventory.views.ProductUpdateSerializer.save",
            side_effect=IntegrityError,
        ):
            response = self.client.patch(
                reverse("product-detail", args=[product.pk]),
                {"price": "12.50"},
                format="json",
            )
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)

    def test_delete_without_batches_soft_deletes(self):
        product = make_product()
        response = self.client.delete(reverse("product-detail", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

    def test_delete_with_active_stocked_batch_returns_409(self):
        product = make_product()
        make_batch(product, current_qty=5)
        response = self.client.delete(reverse("product-detail", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_409_CONFLICT)
        product.refresh_from_db()
        self.assertTrue(product.is_active)

    def test_delete_ignores_zero_qty_and_non_active_batches(self):
        product = make_product()
        make_batch(product, current_qty=0)
        make_batch(product, current_qty=5, status=Batch.Status.REMOVED)
        response = self.client.delete(reverse("product-detail", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_204_NO_CONTENT)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

    def test_delete_already_inactive_returns_400(self):
        product = make_product(is_active=False)
        response = self.client.delete(reverse("product-detail", args=[product.pk]))
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProductBulkDeleteViewTests(AuthenticatedAPITestCase):
    url = reverse("product-bulk-delete")

    def test_deactivates_listed_products_only(self):
        a = make_product()
        b = make_product()
        untouched = make_product()
        response = self.client.post(self.url, {"ids": [a.pk, b.pk]}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"deleted": 2})
        a.refresh_from_db()
        b.refresh_from_db()
        untouched.refresh_from_db()
        self.assertFalse(a.is_active)
        self.assertFalse(b.is_active)
        self.assertTrue(untouched.is_active)

    def test_any_product_with_stock_blocks_whole_request(self):
        clear = make_product()
        stocked = make_product()
        make_batch(stocked, current_qty=5)
        response = self.client.post(
            self.url, {"ids": [clear.pk, stocked.pk]}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        clear.refresh_from_db()
        stocked.refresh_from_db()
        self.assertTrue(clear.is_active)
        self.assertTrue(stocked.is_active)

    def test_zero_qty_and_non_active_batches_do_not_block(self):
        product = make_product()
        make_batch(product, current_qty=0)
        make_batch(product, current_qty=5, status=Batch.Status.REMOVED)
        response = self.client.post(self.url, {"ids": [product.pk]}, format="json")
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        product.refresh_from_db()
        self.assertFalse(product.is_active)

    def test_missing_ids_returns_400(self):
        response = self.client.post(self.url, {}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)


class ProductBulkCategoryViewTests(AuthenticatedAPITestCase):
    url = reverse("product-bulk-category")

    def test_updates_listed_products_only(self):
        a = make_product(category=Product.Category.OTC)
        b = make_product(category=Product.Category.OTC)
        untouched = make_product(category=Product.Category.OTC)
        response = self.client.post(
            self.url,
            {"ids": [a.pk, b.pk], "category": Product.Category.PRESCRIPTION.value},
            format="json",
        )
        self.assertEqual(response.status_code, status.HTTP_200_OK)
        self.assertEqual(response.data, {"updated": 2})
        a.refresh_from_db()
        b.refresh_from_db()
        untouched.refresh_from_db()
        self.assertEqual(a.category, Product.Category.PRESCRIPTION)
        self.assertEqual(b.category, Product.Category.PRESCRIPTION)
        self.assertEqual(untouched.category, Product.Category.OTC)

    def test_invalid_category_returns_400_and_changes_nothing(self):
        product = make_product(category=Product.Category.OTC)
        response = self.client.post(
            self.url, {"ids": [product.pk], "category": "nonexistent"}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)
        product.refresh_from_db()
        self.assertEqual(product.category, Product.Category.OTC)

    def test_missing_category_returns_400(self):
        product = make_product()
        response = self.client.post(self.url, {"ids": [product.pk]}, format="json")
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)

    def test_missing_ids_returns_400(self):
        response = self.client.post(
            self.url, {"category": Product.Category.OTC.value}, format="json"
        )
        self.assertEqual(response.status_code, status.HTTP_400_BAD_REQUEST)