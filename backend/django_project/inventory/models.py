from django.db import models


class InventoryItem(models.Model):
    name = models.CharField(max_length=80)
    dosage = models.CharField(max_length=30, blank=True, null=True)
    NAFDAC = models.CharField(max_length=10, unique=True)
    category = models.CharField(max_length=50)
    quantity = models.IntegerField()
    unit_price = models.DecimalField(max_digits=8, decimal_places=2)
    expiry_date = models.DateField()

    def __str__(self):
        return self.name