from contextlib import ExitStack, contextmanager
from datetime import date, datetime, timedelta
from decimal import Decimal
from unittest.mock import patch
from zoneinfo import ZoneInfo

from django.contrib.auth import get_user_model
from django.test import TestCase
from django.urls import reverse
from django.utils import timezone
from rest_framework.test import APITestCase

from core.views import (
    get_expiry_data,
    get_low_stock,
    get_low_stock_list,
    month_start,
    to_aware,
)
from inventory.models import Batch, Product
from sales.models import Sale, SaleItem

User = get_user_model()

LAGOS = ZoneInfo("Africa/Lagos")
NOW = datetime(2026, 6, 17, 14, 30, tzinfo=LAGOS)
TODAY = NOW.date()
REAL_LOCALTIME = timezone.localtime


def dt(y, m, d, h=0, mi=0, s=0):
    return datetime(y, m, d, h, mi, s, tzinfo=LAGOS)


@contextmanager
def frozen(now):
    def fake_localtime(value=None, tz=None):
        if value is None:
            return now
        return REAL_LOCALTIME(value, tz)

    with patch("django.utils.timezone.localdate", return_value=now.date()), patch(
        "django.utils.timezone.localtime", side_effect=fake_localtime
    ):
        yield


class FrozenTimeMixin:
    def setUp(self):
        super().setUp()
        stack = ExitStack()
        stack.enter_context(frozen(NOW))
        self.addCleanup(stack.close)


def make_product(**overrides):
    data = {"name": "Paracetamol", "strength": "500mg", "price": "10.00"}
    data.update(overrides)
    return Product.objects.create(**data)


def make_batch(product, qty=1000, expiry_date=None, current_qty=None):
    batch = Batch.objects.create(
        product=product,
        initial_qty=qty,
        total_cost="100.00",
        expiry_date=expiry_date,
    )
    if current_qty is not None:
        Batch.objects.filter(pk=batch.pk).update(current_qty=current_qty)
        batch.refresh_from_db()
    return batch


def make_sale(user, sold_at, lines, is_void=False):
    sale = Sale.objects.create(sold_by=user, datetime_sold=sold_at, is_void=is_void)
    for batch, qty, price in lines:
        SaleItem.objects.create(
            sale=sale,
            batch=batch,
            unit_price=price,
            unit_cost="1.00",
            qty_sold=qty,
        )
    return sale


class MonthStartTests(TestCase):

    def test_zero_months_back_returns_first_of_current_month(self):
        self.assertEqual(month_start(date(2026, 6, 17), 0), date(2026, 6, 1))

    def test_crosses_year_boundary(self):
        self.assertEqual(month_start(date(2026, 1, 15), 1), date(2025, 12, 1))

    def test_eleven_months_back_from_january(self):
        self.assertEqual(month_start(date(2026, 1, 15), 11), date(2025, 2, 1))

    def test_twelve_months_back_is_same_month_previous_year(self):
        self.assertEqual(month_start(date(2026, 1, 15), 12), date(2025, 1, 1))

    def test_month_end_day_does_not_overflow(self):
        self.assertEqual(month_start(date(2026, 3, 31), 1), date(2026, 2, 1))


class ToAwareTests(TestCase):

    def test_returns_aware_midnight_in_local_timezone(self):
        result = to_aware(date(2026, 6, 17))
        self.assertIsNotNone(result.utcoffset())
        self.assertEqual(result.utcoffset(), timedelta(hours=1))
        self.assertEqual((result.hour, result.minute, result.second), (0, 0, 0))
        self.assertEqual(result.date(), date(2026, 6, 17))


class GetLowStockTests(FrozenTimeMixin, TestCase):

    def setUp(self):
        super().setUp()
        self.low = make_product(name="Low")
        make_batch(self.low, qty=5)
        self.high = make_product(name="High")
        make_batch(self.high, qty=50)

    def names(self):
        return {p.name for p in get_low_stock()}

    def test_get_low_stock_returns_correct_output(self):
        self.assertEqual(self.names(), {"Low"})
        self.assertEqual(get_low_stock().get(pk=self.low.pk).total_qty, 5)

    def test_get_low_stock_excludes_inactive_products(self):
        inactive = make_product(name="Inactive", is_active=False)
        make_batch(inactive, qty=1)
        self.assertNotIn("Inactive", self.names())

    def test_get_low_stock_excludes_expired_products(self):
        product = make_product(name="ExpiredOnly")
        make_batch(product, qty=50, expiry_date=TODAY - timedelta(days=1))
        self.assertIn("ExpiredOnly", self.names())
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 0)

    def test_get_low_stock_excludes_zero_qty_batches(self):
        product = make_product(name="Emptied")
        make_batch(product, qty=50, current_qty=0)
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 0)

    def test_get_low_stock_includes_products_with_no_batches(self):
        product = make_product(name="NoBatches")
        self.assertIn("NoBatches", self.names())
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 0)

    def test_get_low_stock_includes_batches_at_threshold_boundary(self):
        at = make_product(name="AtThreshold")
        make_batch(at, qty=10)
        above = make_product(name="AboveThreshold")
        make_batch(above, qty=11)
        self.assertIn("AtThreshold", self.names())
        self.assertNotIn("AboveThreshold", self.names())

    def test_products_with_multiple_batches_are_summed(self):
        product = make_product(name="Multi")
        make_batch(product, qty=4)
        make_batch(product, qty=5)
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 9)
        other = make_product(name="Multi2")
        make_batch(other, qty=6)
        make_batch(other, qty=6)
        self.assertNotIn("Multi2", self.names())

    def test_batch_expiring_today_is_not_counted(self):
        product = make_product(name="ExpiresToday")
        make_batch(product, qty=50, expiry_date=TODAY)
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 0)

    def test_null_expiry_batches_are_counted(self):
        product = make_product(name="NoExpiry")
        make_batch(product, qty=7, expiry_date=None)
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 7)

    def test_only_valid_batches_are_summed_in_mixed_stock(self):
        product = make_product(name="Mixed")
        make_batch(product, qty=3)
        make_batch(product, qty=50, expiry_date=TODAY - timedelta(days=5))
        make_batch(product, qty=50, current_qty=0)
        make_batch(product, qty=4, expiry_date=TODAY + timedelta(days=30))
        self.assertEqual(get_low_stock().get(pk=product.pk).total_qty, 7)

    def test_threshold_zero_with_no_batches_is_included(self):
        make_product(name="ZeroThreshold", reorder_threshold=0)
        self.assertIn("ZeroThreshold", self.names())

    def test_threshold_zero_with_stock_is_excluded(self):
        product = make_product(name="ZeroThresholdStocked", reorder_threshold=0)
        make_batch(product, qty=1)
        self.assertNotIn("ZeroThresholdStocked", self.names())


class GetLowStockListTests(FrozenTimeMixin, TestCase):

    def test_ordered_by_gap_then_name_then_strength(self):
        make_product(name="Zinc", strength="50mg", reorder_threshold=10)
        make_product(name="Aspirin", strength="500mg", reorder_threshold=10)
        make_product(name="Aspirin", strength="100mg", reorder_threshold=10)
        make_product(name="Big", strength="1mg", reorder_threshold=20)
        small = make_product(name="Small", strength="1mg", reorder_threshold=10)
        make_batch(small, qty=5)

        result = [(p.name, p.strength) for p in get_low_stock_list()]

        self.assertEqual(
            result,
            [
                ("Big", "1mg"),
                ("Aspirin", "100mg"),
                ("Aspirin", "500mg"),
                ("Zinc", "50mg"),
                ("Small", "1mg"),
            ],
        )

    def test_gap_is_correct(self):
        none = make_product(name="NoBatches", reorder_threshold=10)
        partial = make_product(name="Partial", reorder_threshold=10)
        make_batch(partial, qty=4)

        gaps = {p.pk: p.gap for p in get_low_stock_list()}

        self.assertEqual(gaps[none.pk], 10)
        self.assertEqual(gaps[partial.pk], 6)

    def test_gap_is_zero_at_threshold(self):
        product = make_product(name="AtThreshold", reorder_threshold=10)
        make_batch(product, qty=10)
        self.assertEqual(get_low_stock_list()[0].gap, 0)

    def test_empty_when_nothing_is_low(self):
        product = make_product()
        make_batch(product, qty=50)
        self.assertEqual(get_low_stock_list(), [])


class GetExpiryDataTests(FrozenTimeMixin, TestCase):

    def setUp(self):
        super().setUp()
        self.product = make_product()
        self.threshold = self.product.expiry_threshold

    def test_empty_database_returns_two_empty_lists(self):
        self.assertEqual(get_expiry_data(), ([], []))

    def test_expiry_today_is_expired(self):
        batch = make_batch(self.product, expiry_date=TODAY)
        expired, exp_soon = get_expiry_data()
        self.assertEqual(expired, [batch])
        self.assertEqual(exp_soon, [])

    def test_expiry_yesterday_is_expired_and_not_expiring_soon(self):
        batch = make_batch(self.product, expiry_date=TODAY - timedelta(days=1))
        expired, exp_soon = get_expiry_data()
        self.assertEqual(expired, [batch])
        self.assertEqual(exp_soon, [])

    def test_expiry_tomorrow_is_expiring_soon_not_expired(self):
        batch = make_batch(self.product, expiry_date=TODAY + timedelta(days=1))
        expired, exp_soon = get_expiry_data()
        self.assertEqual(expired, [])
        self.assertEqual(exp_soon, [batch])

    def test_expiring_soon_boundary_at_threshold(self):
        inside = make_batch(
            self.product, expiry_date=TODAY + timedelta(days=self.threshold)
        )
        make_batch(
            self.product, expiry_date=TODAY + timedelta(days=self.threshold + 1)
        )
        expired, exp_soon = get_expiry_data()
        self.assertEqual(expired, [])
        self.assertEqual(exp_soon, [inside])

    def test_non_pharma_product_uses_its_own_threshold(self):
        product = make_product(name="Plaster", is_pharma=False)
        threshold = product.expiry_threshold
        inside = make_batch(product, expiry_date=TODAY + timedelta(days=threshold))
        make_batch(product, expiry_date=TODAY + timedelta(days=threshold + 1))
        expired, exp_soon = get_expiry_data()
        self.assertEqual(exp_soon, [inside])

    def test_excludes_zero_qty_batches(self):
        make_batch(self.product, expiry_date=TODAY - timedelta(days=1), current_qty=0)
        self.assertEqual(get_expiry_data(), ([], []))

    def test_excludes_null_expiry(self):
        make_batch(self.product, expiry_date=None)
        self.assertEqual(get_expiry_data(), ([], []))

    def test_excludes_inactive_products(self):
        inactive = make_product(name="Inactive", is_active=False)
        make_batch(inactive, expiry_date=TODAY - timedelta(days=1))
        self.assertEqual(get_expiry_data(), ([], []))

    def test_both_lists_ordered_by_expiry_date(self):
        e2 = make_batch(self.product, expiry_date=TODAY - timedelta(days=2))
        e1 = make_batch(self.product, expiry_date=TODAY - timedelta(days=10))
        s2 = make_batch(self.product, expiry_date=TODAY + timedelta(days=20))
        s1 = make_batch(self.product, expiry_date=TODAY + timedelta(days=5))
        expired, exp_soon = get_expiry_data()
        self.assertEqual(expired, [e1, e2])
        self.assertEqual(exp_soon, [s1, s2])


class DashboardPermissionTests(FrozenTimeMixin, APITestCase):

    URLS = [
        ("dashboard-revenue-today", {}),
        ("dashboard-low-stock-count", {}),
        ("dashboard-expiry-count", {}),
        ("dashboard-low-stock", {}),
        ("dashboard-expiry", {}),
        ("dashboard-revenue-chart", {"period": "daily"}),
    ]

    def setUp(self):
        super().setUp()
        self.manager = User.objects.create_user(email="manager@gmail.com", name="Manager", password="!SuperManager123")
        self.manager.role = "manager"
        self.manager.save()
        self.staff = User.objects.create_user(email="staff@gmail.com", name="Staff", password="!SuperStaff123")

    def test_unauthenticated_is_rejected(self):
        for name, params in self.URLS:
            with self.subTest(name=name):
                response = self.client.get(reverse(name), params)
                self.assertIn(response.status_code, (401, 403))

    def test_staff_is_forbidden(self):
        self.client.force_authenticate(self.staff)
        for name, params in self.URLS:
            with self.subTest(name=name):
                response = self.client.get(reverse(name), params)
                self.assertEqual(response.status_code, 403)

    def test_manager_is_allowed(self):
        self.client.force_authenticate(self.manager)
        for name, params in self.URLS:
            with self.subTest(name=name):
                response = self.client.get(reverse(name), params)
                self.assertEqual(response.status_code, 200)


class LowStockViewTests(FrozenTimeMixin, APITestCase):

    def setUp(self):
        super().setUp()
        self.manager = User.objects.create_user(email="manager@gmail.com", name="Manager", password="!SuperManager123")
        self.manager.role = "manager"
        self.manager.save()
        self.client.force_authenticate(self.manager)

    def test_items_and_count_match_low_stock_products(self):
        make_product(name="Low1")
        make_product(name="Low2")
        high = make_product(name="High")
        make_batch(high, qty=50)

        items = self.client.get(reverse("dashboard-low-stock")).data["items"]
        count = self.client.get(reverse("dashboard-low-stock-count")).data["count"]

        self.assertEqual(len(items), 2)
        self.assertEqual(count, 2)

    def test_empty_result(self):
        high = make_product(name="High")
        make_batch(high, qty=50)

        items = self.client.get(reverse("dashboard-low-stock")).data["items"]
        count = self.client.get(reverse("dashboard-low-stock-count")).data["count"]

        self.assertEqual(list(items), [])
        self.assertEqual(count, 0)


class ExpiryViewTests(FrozenTimeMixin, APITestCase):

    def setUp(self):
        super().setUp()
        self.manager = User.objects.create_user(email="manager@gmail.com", name="Manager", password="!SuperManager123")
        self.manager.role = "manager"
        self.manager.save()
        self.client.force_authenticate(self.manager)
        self.product = make_product()

    def test_dashboard_and_count_agree(self):
        make_batch(self.product, expiry_date=TODAY - timedelta(days=1))
        make_batch(self.product, expiry_date=TODAY)
        make_batch(self.product, expiry_date=TODAY + timedelta(days=10))
        make_batch(self.product, expiry_date=TODAY + timedelta(days=500))

        dashboard = self.client.get(reverse("dashboard-expiry")).data
        counts = self.client.get(reverse("dashboard-expiry-count")).data

        self.assertEqual(len(dashboard["expired"]), 2)
        self.assertEqual(len(dashboard["exp_soon"]), 1)
        self.assertEqual(counts["expired_count"], 2)
        self.assertEqual(counts["exp_soon_count"], 1)

    def test_zeros_when_nothing_expiring(self):
        make_batch(self.product, expiry_date=TODAY + timedelta(days=500))

        dashboard = self.client.get(reverse("dashboard-expiry")).data
        counts = self.client.get(reverse("dashboard-expiry-count")).data

        self.assertEqual(list(dashboard["expired"]), [])
        self.assertEqual(list(dashboard["exp_soon"]), [])
        self.assertEqual(counts["expired_count"], 0)
        self.assertEqual(counts["exp_soon_count"], 0)


class TodayRevenueViewTests(FrozenTimeMixin, APITestCase):

    def setUp(self):
        super().setUp()
        self.manager = User.objects.create_user(email="manager@gmail.com", name="Manager", password="!SuperManager123")
        self.manager.role = "manager"
        self.manager.save()
        self.client.force_authenticate(self.manager)
        self.batch = make_batch(make_product())
        self.url = reverse("dashboard-revenue-today")

    def total(self):
        return Decimal(str(self.client.get(self.url).data["total_revenue"]))

    def test_sums_across_items_and_sales(self):
        make_sale(
            self.manager,
            dt(2026, 6, 17, 9),
            [(self.batch, 2, "5.00"), (self.batch, 3, "2.50")],
        )
        make_sale(self.manager, dt(2026, 6, 17, 11), [(self.batch, 1, "10.00")])
        self.assertEqual(self.total(), Decimal("27.50"))

    def test_excludes_void_sales(self):
        make_sale(self.manager, dt(2026, 6, 17, 9), [(self.batch, 1, "10.00")])
        make_sale(
            self.manager, dt(2026, 6, 17, 10), [(self.batch, 5, "10.00")], is_void=True
        )
        self.assertEqual(self.total(), Decimal("10.00"))

    def test_excludes_just_before_midnight(self):
        make_sale(
            self.manager, dt(2026, 6, 16, 23, 59, 59), [(self.batch, 1, "10.00")]
        )
        self.assertEqual(self.total(), Decimal("0.00"))

    def test_includes_sale_exactly_at_midnight(self):
        make_sale(self.manager, dt(2026, 6, 17, 0, 0, 0), [(self.batch, 1, "10.00")])
        self.assertEqual(self.total(), Decimal("10.00"))

    def test_includes_sale_exactly_at_now(self):
        make_sale(self.manager, NOW, [(self.batch, 1, "10.00")])
        self.assertEqual(self.total(), Decimal("10.00"))

    def test_excludes_sales_after_now(self):
        make_sale(
            self.manager, NOW + timedelta(minutes=1), [(self.batch, 1, "10.00")]
        )
        self.assertEqual(self.total(), Decimal("0.00"))

    def test_no_sales_returns_zero(self):
        self.assertEqual(self.total(), Decimal("0.00"))

    def test_date_and_as_of_match_current_time(self):
        data = self.client.get(self.url).data
        self.assertEqual(str(data["date"]), "2026-06-17")
        self.assertTrue(str(data["as_of"]).startswith("2026-06-17T14:30:00"))


class RevenueChartViewTests(FrozenTimeMixin, APITestCase):

    def setUp(self):
        super().setUp()
        self.manager = User.objects.create_user(email="manager@gmail.com", name="Manager", password="!SuperManager123")
        self.manager.role = "manager"
        self.manager.save()
        self.client.force_authenticate(self.manager)
        self.batch = make_batch(make_product())
        self.url = reverse("dashboard-revenue-chart")

    def chart(self, period):
        response = self.client.get(self.url, {"period": period})
        self.assertEqual(response.status_code, 200)
        points = response.data["data"]
        dates = [str(p["date"]) for p in points]
        revenue = {str(p["date"]): Decimal(str(p["revenue"])) for p in points}
        return dates, revenue

    def sell(self, sold_at, qty=1, price="10.00", is_void=False):
        make_sale(self.manager, sold_at, [(self.batch, qty, price)], is_void=is_void)

    def test_invalid_period_returns_400(self):
        response = self.client.get(self.url, {"period": "yearly"})
        self.assertEqual(response.status_code, 400)

    def test_missing_period_returns_400(self):
        response = self.client.get(self.url)
        self.assertEqual(response.status_code, 400)

    def test_response_includes_period(self):
        response = self.client.get(self.url, {"period": "weekly"})
        self.assertEqual(response.data["period"], "weekly")

    def test_daily_returns_30_points_ending_today(self):
        dates, _ = self.chart("daily")
        self.assertEqual(len(dates), 30)
        self.assertEqual(dates[-1], "2026-06-17")
        self.assertEqual(dates[0], "2026-05-19")

    def test_weekly_returns_12_monday_aligned_points(self):
        dates, _ = self.chart("weekly")
        self.assertEqual(len(dates), 12)
        self.assertEqual(dates[-1], "2026-06-15")
        self.assertEqual(dates[0], "2026-03-30")
        for d in dates:
            self.assertEqual(date.fromisoformat(d).weekday(), 0)

    def test_monthly_returns_12_first_of_month_points(self):
        dates, _ = self.chart("monthly")
        self.assertEqual(len(dates), 12)
        self.assertEqual(dates[-1], "2026-06-01")
        self.assertEqual(dates[0], "2025-07-01")
        for d in dates:
            self.assertEqual(date.fromisoformat(d).day, 1)

    def test_empty_buckets_are_zero_filled(self):
        for period in ("daily", "weekly", "monthly"):
            with self.subTest(period=period):
                _, revenue = self.chart(period)
                self.assertTrue(all(v == Decimal("0.00") for v in revenue.values()))

    def test_daily_sales_land_in_correct_bucket(self):
        self.sell(dt(2026, 6, 14, 12), qty=2, price="10.00")
        _, revenue = self.chart("daily")
        self.assertEqual(revenue["2026-06-14"], Decimal("20.00"))
        self.assertEqual(sum(revenue.values()), Decimal("20.00"))

    def test_multiple_items_in_same_bucket_are_summed(self):
        self.sell(dt(2026, 6, 14, 9), qty=1, price="10.00")
        make_sale(
            self.manager,
            dt(2026, 6, 14, 15),
            [(self.batch, 2, "5.00"), (self.batch, 3, "1.00")],
        )
        _, revenue = self.chart("daily")
        self.assertEqual(revenue["2026-06-14"], Decimal("23.00"))

    def test_void_sales_are_excluded(self):
        self.sell(dt(2026, 6, 14, 9), qty=1, price="10.00", is_void=True)
        _, revenue = self.chart("daily")
        self.assertEqual(sum(revenue.values()), Decimal("0.00"))

    def test_daily_sale_before_first_bucket_is_excluded(self):
        self.sell(dt(2026, 5, 18, 23, 59, 59))
        self.sell(dt(2026, 5, 19, 0, 0, 0), price="3.00")
        _, revenue = self.chart("daily")
        self.assertEqual(revenue["2026-05-19"], Decimal("3.00"))
        self.assertEqual(sum(revenue.values()), Decimal("3.00"))

    def test_weekly_sale_before_first_bucket_is_excluded(self):
        self.sell(dt(2026, 3, 29, 23, 59, 59))
        _, revenue = self.chart("weekly")
        self.assertEqual(sum(revenue.values()), Decimal("0.00"))

    def test_monthly_sale_before_first_bucket_is_excluded(self):
        self.sell(dt(2025, 6, 30, 23, 59, 59))
        _, revenue = self.chart("monthly")
        self.assertEqual(sum(revenue.values()), Decimal("0.00"))

    def test_weekly_boundary_sunday_night_vs_monday_morning(self):
        self.sell(dt(2026, 6, 14, 23, 59, 59), price="4.00")
        self.sell(dt(2026, 6, 15, 0, 0, 0), price="6.00")
        _, revenue = self.chart("weekly")
        self.assertEqual(revenue["2026-06-08"], Decimal("4.00"))
        self.assertEqual(revenue["2026-06-15"], Decimal("6.00"))

    def test_monthly_boundary_month_end_vs_month_start(self):
        self.sell(dt(2026, 5, 31, 23, 59, 59), price="4.00")
        self.sell(dt(2026, 6, 1, 0, 0, 0), price="6.00")
        _, revenue = self.chart("monthly")
        self.assertEqual(revenue["2026-05-01"], Decimal("4.00"))
        self.assertEqual(revenue["2026-06-01"], Decimal("6.00"))

    def test_monthly_when_today_is_month_end(self):
        end_of_month = dt(2026, 3, 31, 10)
        with frozen(end_of_month):
            self.sell(dt(2026, 3, 31, 9), price="8.00")
            dates, revenue = self.chart("monthly")
        self.assertEqual(len(dates), 12)
        self.assertEqual(dates[-1], "2026-03-01")
        self.assertEqual(dates[0], "2025-04-01")
        self.assertIn("2026-02-01", dates)
        self.assertEqual(revenue["2026-03-01"], Decimal("8.00"))

    def test_weekly_when_today_is_sunday(self):
        sunday = dt(2026, 6, 21, 10)
        with frozen(sunday):
            dates, _ = self.chart("weekly")
        self.assertEqual(dates[-1], "2026-06-15")
        self.assertEqual(len(dates), 12)

    def test_weekly_when_today_is_monday(self):
        monday = dt(2026, 6, 15, 10)
        with frozen(monday):
            dates, _ = self.chart("weekly")
        self.assertEqual(dates[-1], "2026-06-15")
        self.assertEqual(len(dates), 12)