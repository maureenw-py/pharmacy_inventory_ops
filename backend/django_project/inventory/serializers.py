from rest_framework import serializers
from .models import InventoryItem
from rest_framework.validators import UniqueValidator


class InventoryItemSerializer(serializers.ModelSerializer):
    NAFDAC = serializers.RegexField(
    regex=r'^(A4|04|B4)-\d{4,6}[A-Z]?$',
    validators=[UniqueValidator(
        queryset=InventoryItem.objects.all(),
        message='An item with this NAFDAC number already exists.'
    )],
    error_messages={'invalid': 'The number you have entered does not match the NAFDAC standard format. Double-check and try again.'}
)
    quantity = serializers.IntegerField(min_value=0)
    expiry_date = serializers.DateField(format='%d-%m-%Y', input_formats=['%d-%m-%Y', 'iso-8601'])

    class Meta:
        model = InventoryItem
        fields = ['name', 'dosage', 'NAFDAC', 'category', 'quantity', 'unit_price', 'expiry_date']
    

