from django.utils import timezone
from rest_framework import serializers

from inventory.models import Batch


class LowStockItemSerializer(serializers.Serializer):
    name = serializers.CharField(source="full_name")
    current_quantity = serializers.IntegerField(source="total_qty")
    reorder_threshold = serializers.IntegerField()
    gap = serializers.IntegerField()


class LowStockResponseSerializer(serializers.Serializer):
    items = LowStockItemSerializer(many=True)


class LowStockCountSerializer(serializers.Serializer):
    count = serializers.IntegerField()


class ExpiredBatchSerializer(serializers.ModelSerializer):
    name = serializers.CharField(source="product", read_only=True)
    code = serializers.CharField(source="batch_code", read_only=True)
    days_left = serializers.SerializerMethodField()

    class Meta:
        model = Batch
        fields = ["id", "name", "code", "current_qty", "days_left"]
        read_only_fields = fields

    def get_days_left(self, obj):
        return (obj.expiry_date - timezone.localdate()).days
    

class TodayRevenueSerializer(serializers.Serializer):
    date = serializers.DateField()
    as_of = serializers.DateTimeField()
    total_revenue = serializers.DecimalField(max_digits=14, decimal_places=2)


class ChartQuerySerializer(serializers.Serializer):
    period = serializers.ChoiceField(choices=["daily", "weekly", "monthly"])


class ChartPointSerializer(serializers.Serializer):
    date = serializers.DateField()
    revenue = serializers.DecimalField(max_digits=14, decimal_places=2)



    
