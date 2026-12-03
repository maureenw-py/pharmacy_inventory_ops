from django.db import models, transaction
from inventory.models import Batch
from accounts.models import User
from django.core.validators import MinValueValidator
from django.utils import timezone
from decimal import Decimal
from django.core.exceptions import ValidationError
from django.db.models import DecimalField, F, Sum


class Sale(models.Model):
    sold_by = models.ForeignKey(User, on_delete=models.PROTECT)
    datetime_sold = models.DateTimeField(default=timezone.now)
    receipt_number = models.CharField(max_length=20, unique=True, null=True, editable=False)
    is_void = models.BooleanField(default=False)
    
    def save(self, *args, **kwargs):
        super().save(*args, **kwargs)
        if not self.receipt_number:
            self.receipt_number = f"RCP-{self.pk:06d}"
            super().save(update_fields=["receipt_number"])

    @property
    def total(self):
        result = self.items.aggregate(
            total=Sum(F("qty_sold") * F("unit_price"), output_field=DecimalField(max_digits=12, decimal_places=2))
        )["total"]
        return result or Decimal("0.00")
    
    def __str__(self):
        return f"{self.receipt_number} ({self.datetime_sold:%Y-%m-%d %H:%M})"
    
    def delete(self, *args, **kwargs):
        raise ValidationError("Sales records cannot be deleted.")


class SaleItem(models.Model):
    sale = models.ForeignKey(Sale, on_delete=models.PROTECT, related_name="items")
    batch =  models.ForeignKey(Batch, on_delete=models.PROTECT)
    product_name = models.CharField(max_length=110)
    unit_price = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    unit_cost = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    qty_sold = models.PositiveIntegerField(validators=[MinValueValidator(1)])

    class Meta:
        ordering = ["sale__datetime_sold"]

    @property
    def full_name(self):
        return f"{self.qty_sold} x {self.product_name} ({self.batch})"

    def __str__(self):
        return self.full_name
    
    def save(self, *args, **kwargs):

        if not self._state.adding:
            raise ValidationError("Sale items cannot be edited.")
        
        with transaction.atomic():
            batch = Batch.objects.select_for_update().get(pk=self.batch_id)

            if batch.expiry_date and timezone.localdate() >= batch.expiry_date:
                raise ValidationError({"batch": f"Batch expired on {batch.expiry_date} and should not be sold."})
            
            if self.qty_sold > batch.current_qty:
                raise ValidationError({"qty_sold": f"Only {batch.current_qty} left in this batch."})
            
            batch.current_qty -= self.qty_sold
            batch.save(update_fields=["current_qty"])

            if not self.product_name:
                self.product_name = str(batch.product)

            if self.unit_cost is None:
                self.unit_cost = (batch.total_cost / batch.initial_qty).quantize(Decimal("0.01"))

            super().save(*args, **kwargs)
    
    def delete(self, *args, **kwargs):
        raise ValidationError("Sales records cannot be deleted.")


