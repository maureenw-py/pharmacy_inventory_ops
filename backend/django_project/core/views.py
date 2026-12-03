from django.db.models import F, IntegerField, Q, Sum
from django.db.models.functions import Coalesce
from django.utils import timezone
from .serializers import ExpiredBatchSerializer, TodayRevenueSerializer, ChartQuerySerializer, ChartPointSerializer, LowStockResponseSerializer, LowStockCountSerializer
from rest_framework.permissions import IsAuthenticated
from rest_framework.response import Response
from rest_framework.views import APIView
from inventory.models import Product
from .permissions import ManagerOnly

from datetime import timedelta
from django.db.models import DateField
from django.db.models.functions import TruncDate, TruncMonth, TruncWeek
from sales.models import SaleItem

from inventory.models import Batch
from decimal import Decimal
from django.db.models import DecimalField, F, Sum

from datetime import date, datetime, time

REVENUE = Sum(
    F("qty_sold") * F("unit_price"),
    output_field=DecimalField(max_digits=14, decimal_places=2),
)

ZERO = Decimal("0.00")

def month_start(today, months_back):
    total = today.year * 12 + (today.month - 1) - months_back
    return date(total // 12, total % 12 + 1, 1)


def to_aware(d):
    return timezone.make_aware(datetime.combine(d, time.min))


def get_low_stock():
    today = timezone.localdate()
    b =  Q(batches__current_qty__gt=0) & (
            Q(batches__expiry_date__isnull=True) | Q(batches__expiry_date__gt=today)
        )

    return Product.objects.filter(is_active=True).annotate(
                total_qty=Coalesce(
                    Sum("batches__current_qty", filter=b),
                    0,
                    output_field=IntegerField(),
                )
            ).filter(total_qty__lte=F("reorder_threshold"))


def get_low_stock_list():
    low_stock = get_low_stock()
    products = (low_stock.annotate(
                gap=F("reorder_threshold") - F("total_qty")
            )
            .order_by("-gap", "name", "strength")
        )

    return list(products)


def get_expiry_data():
    today = timezone.localdate()
    batches = (
            Batch.objects.select_related("product")
            .filter(
                current_qty__gt=0,
                expiry_date__isnull=False,
                product__is_active=True,
                product__tracks_expiry=True,
            )
            .order_by("expiry_date")
        )

    expired = []
    exp_soon = []
    for batch in batches:
        if batch.expiry_date <= today:
            expired.append(batch)
        elif batch.expiring_soon:
            exp_soon.append(batch)

    return expired, exp_soon

class LowStockView(APIView):
    permission_classes = [IsAuthenticated, ManagerOnly]

    def get(self, request):
        serializer = LowStockResponseSerializer({"items": get_low_stock_list()})
        return Response(serializer.data)
    
class LowStockCountView(APIView):
    permission_classes = [IsAuthenticated, ManagerOnly]

    def get(self, request):
        serializer = LowStockCountSerializer({"count": get_low_stock().count()})
        return Response(serializer.data)
    
class ExpiredStockDashboardView(APIView):
    permission_classes = [IsAuthenticated, ManagerOnly]

    def get(self, request):
        expired, exp_soon = get_expiry_data()
        return Response({
            "expired": ExpiredBatchSerializer(expired, many=True).data,
            "exp_soon": ExpiredBatchSerializer(exp_soon, many=True).data,
        })
    
class ExpiredCountView(APIView):
    permission_classes = [IsAuthenticated, ManagerOnly]

    def get(self, request):
        expired, exp_soon = get_expiry_data()
        return Response({
            "expired_count": len(expired),
            "exp_soon_count": len(exp_soon),
        })
    
class TodayRevenueView(APIView):
    permission_classes = [IsAuthenticated, ManagerOnly]

    def get(self, request):
        now = timezone.localtime()
        start = now.replace(hour=0, minute=0, second=0, microsecond=0)

        total = SaleItem.objects.filter(
            sale__is_void=False,
            sale__datetime_sold__gte=start,
            sale__datetime_sold__lte=now,
        ).aggregate(total=REVENUE)["total"] or ZERO

        serializer = TodayRevenueSerializer({
            "date": now.date(),
            "as_of": now,
            "total_revenue": total,
        })
        return Response(serializer.data)

class RevenueChartView(APIView):
    permission_classes = [IsAuthenticated, ManagerOnly]

    def get(self, request):
        query = ChartQuerySerializer(data=request.query_params)
        query.is_valid(raise_exception=True)
        period = query.validated_data["period"]

        today = timezone.localdate()

        if period == "daily":
            buckets = [today - timedelta(days=29 - i) for i in range(30)]
            trunc = TruncDate("sale__datetime_sold")
        elif period == "weekly":
            this_monday = today - timedelta(days=today.weekday())
            buckets = [this_monday - timedelta(weeks=11 - i) for i in range(12)]
            trunc = TruncWeek("sale__datetime_sold", output_field=DateField())
        else:
            buckets = [month_start(today, 11 - i) for i in range(12)]
            trunc = TruncMonth("sale__datetime_sold", output_field=DateField())

        rows = (
            SaleItem.objects.filter(
                sale__is_void=False,
                sale__datetime_sold__gte=to_aware(buckets[0]),
            )
            .annotate(bucket=trunc)
            .values("bucket")
            .annotate(revenue=REVENUE)
            .order_by("bucket")
        )

        totals = {row["bucket"]: row["revenue"] for row in rows}
        points = [{"date": b, "revenue": totals.get(b, ZERO)} for b in buckets]

        return Response({
            "period": period,
            "data": ChartPointSerializer(points, many=True).data,
        })
