from rest_framework import serializers
from .models import Batch, Product


class InventoryBatchSerializer(serializers.ModelSerializer):
    class Meta:
        model = Batch
        fields = ["batch_code", "current_qty", "expiry_date", "expiring_soon"]
        read_only_fields = fields


class InventoryListSerializer(serializers.ModelSerializer):
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    total_qty = serializers.IntegerField(read_only=True)
    is_low_stock = serializers.BooleanField(read_only=True)
    batch_count = serializers.IntegerField(read_only=True)
    batch_code = serializers.SerializerMethodField()
    expiry_date = serializers.SerializerMethodField()
    expiring_soon = serializers.SerializerMethodField()
    batches = serializers.SerializerMethodField()

    class Meta:
        model = Product
        fields = [
            "id",
            "full_name",
            "sku",
            "category",
            "category_display",
            "price",
            "reorder_threshold",
            "total_qty",
            "is_low_stock",
            "batch_count",
            "batch_code",
            "expiry_date",
            "expiring_soon",
            "batches",
        ]
        read_only_fields = fields

    def get_batch_code(self, obj):
        if obj.batch_count == 1:
            return obj.inventory_batches[0].batch_code
        return None

    def get_expiry_date(self, obj):
        if not obj.tracks_expiry:
            return None
        return obj.earliest_expiry

    def get_expiring_soon(self, obj):
        if not obj.tracks_expiry or obj.earliest_expiry is None or obj.expiry_threshold is None:
            return False
        return any(b.expiring_soon for b in obj.inventory_batches)

    def get_batches(self, obj):
        if obj.batch_count <= 1:
            return []
        return InventoryBatchSerializer(obj.inventory_batches, many=True).data


