from django.db.models import (
    BooleanField, Count, ExpressionWrapper, F, Min, Prefetch, Q, Sum,
)
from django.db.models.functions import Coalesce
from rest_framework import filters
from rest_framework.generics import ListAPIView
from .serializers import InventoryListSerializer
from rest_framework.permissions import IsAuthenticated
from .models import Batch, Product

class InventoryListView(ListAPIView):
    permission_classes=[IsAuthenticated]
    serializer_class = InventoryListSerializer
    filter_backends = [filters.SearchFilter, filters.OrderingFilter]
    search_fields = ["name", "sku"]
    ordering_fields = ["name", "price", "total_qty", "earliest_expiry"]
    ordering = ["name", "strength"]

    def get_queryset(self):
        stocked = Q(batches__status=Batch.Status.ACTIVE, batches__current_qty__gt=0)

        active_batches = Batch.objects.filter(
            status=Batch.Status.ACTIVE, current_qty__gt=0
        ).order_by("expiry_date")

        queryset = (
            Product.objects.filter(is_active=True)
            .prefetch_related(
                Prefetch("batches", queryset=active_batches, to_attr="inventory_batches")
            )
            .annotate(
                total_qty=Coalesce(Sum("batches__current_qty", filter=stocked), 0),
                batch_count=Count("batches", filter=stocked),
                earliest_expiry=Min("batches__expiry_date", filter=stocked),
            )
            .annotate(
                is_low_stock=ExpressionWrapper(
                    Q(total_qty__lt=F("reorder_threshold")),
                    output_field=BooleanField(),
                )
            )
        )

        category = self.request.query_params.get("category")
        if category:
            queryset = queryset.filter(category=category)

        low_stock = self.request.query_params.get("low_stock")
        if low_stock is not None:
            queryset = queryset.filter(is_low_stock=low_stock.lower() == "true")

        return queryset