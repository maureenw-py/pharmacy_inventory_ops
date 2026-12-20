from django.db import models
from decimal import Decimal
from django.core.validators import MinValueValidator
from django.db.models.functions import Lower
from django.utils import timezone
from django.core.exceptions import ValidationError
from django.conf import settings
import uuid
from django.core.validators import FileExtensionValidator

MAX_IMAGE_SIZE_MB = 2


def validate_image_size(file):
    if file.size > MAX_IMAGE_SIZE_MB * 1024 * 1024:
        raise ValidationError(f"Image must be {MAX_IMAGE_SIZE_MB} MB or smaller.")
    

def expiry_rule_error(tracks_expiry, expiry_date):
    if tracks_expiry and not expiry_date:
        return "Expiry date is required for this product."
    if not tracks_expiry and expiry_date:
        return "This product doesn't track expiry, so leave the expiry date empty."
    return None

class InvalidStatusTransition(Exception):
    pass

class Product(models.Model):

    class Category(models.TextChoices):
        PRESCRIPTION = "prescription", "Prescription Medicines" #pharma
        OTC = "otc", "Over-the-Counter Medicines" #pharma
        VITAMINS = "vitamins_supplements", "Vitamins & Supplements"
        PERSONAL_CARE = "personal_care_hygiene", "Personal Care & Hygiene"
        BABY_MOTHER = "baby_mother_care", "Baby & Mother Care"
        MEDICAL_SUPPLIES = "medical_supplies_devices", "Medical Supplies & Devices" #pharma
        FOOD_BEVERAGES = "food_beverages", "Food & Beverages"
        HOUSEHOLD = "household_cleaning", "Household & Cleaning"
        OTHER = "other", "Other"

    barcode = models.CharField(max_length=120, null=True, unique=True, blank=True)
    name = models.CharField(max_length=80)
    strength = models.CharField(max_length=30, blank=True, default="")
    price = models.DecimalField(max_digits=8, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    reorder_threshold = models.PositiveIntegerField(default=10)
    expiry_threshold = models.PositiveIntegerField(null=True, blank=True, editable=False)
    sku = models.CharField(max_length=40, unique=True, blank=True)
    category = models.CharField(max_length=30, choices=Category.choices, default=Category.OTHER)
    is_active = models.BooleanField(default=True)
    is_pharma = models.BooleanField(default=True)
    tracks_expiry = models.BooleanField(default=True)
    image = models.ImageField(
    upload_to="product_images/",
    blank=True,
    null=True,
    validators=[
        FileExtensionValidator(allowed_extensions=["jpg", "jpeg", "png", "webp"]),
        validate_image_size,
    ],
)
    
    class Meta:
        ordering = ["name", "strength"]
        constraints = [
            models.UniqueConstraint(
            Lower("name"), Lower("strength"),
            name="unique_product_name_strength",
        )
        ]

    def _generate_sku(self):
        while True:
            candidate = f"SKU-{uuid.uuid4().hex[:8].upper()}"
            if not type(self).objects.filter(sku=candidate).exists():
                return candidate

    def save(self, *args, **kwargs):
        self.name = " ".join(w[:1].upper() + w[1:] for w in self.name.split())
        self.strength = "".join(self.strength.split()).lower()

        if not self.tracks_expiry:
            self.expiry_threshold = None
        elif self.is_pharma:
            self.expiry_threshold = 90
        else:
            self.expiry_threshold = 7

        self.sku = (self.sku or "").strip().upper()
        self.barcode = (self.barcode or "").strip() or None

        if not self.sku:
            self.sku = self._generate_sku()
            
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        return f"{self.name} {self.strength}".strip()

    def __str__(self):
        return self.full_name


class Batch(models.Model):
    product = models.ForeignKey(Product, on_delete=models.PROTECT, related_name="batches")
    batch_code = models.CharField(max_length=80, blank=True, default="")
    initial_qty = models.PositiveIntegerField(validators=[MinValueValidator(1)])
    current_qty = models.PositiveIntegerField(null=True, blank=True)
    total_cost = models.DecimalField(max_digits=10, decimal_places=2, validators=[MinValueValidator(Decimal('0.01'))])
    received_date = models.DateField(default=timezone.localdate)
    expiry_date = models.DateField(null=True, blank=True, db_index=True)

    class Status(models.TextChoices):
        ACTIVE = "active", "Active"
        PENDING_REMOVAL = "pending_removal", "Pending removal"
        REMOVED = "removed", "Removed"
        CLEARED = "cleared", "Cleared"

    status = models.CharField(max_length=20, choices=Status.choices, default=Status.ACTIVE, db_index=True)

    ALLOWED_TRANSITIONS = {
        Status.ACTIVE: {Status.PENDING_REMOVAL},
        Status.PENDING_REMOVAL: {Status.ACTIVE, Status.REMOVED},
        Status.REMOVED: {Status.CLEARED},
        Status.CLEARED: set(),
    }

    removal_requested_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    removal_requested_at = models.DateTimeField(null=True, blank=True)
    removal_cancelled_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    removal_cancelled_at = models.DateTimeField(null=True, blank=True)
    removed_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    removed_at = models.DateTimeField(null=True, blank=True)
    cleared_by = models.ForeignKey(settings.AUTH_USER_MODEL, null=True, blank=True, on_delete=models.SET_NULL, related_name="+")
    cleared_at = models.DateTimeField(null=True, blank=True)


    class Meta:
        ordering = ["expiry_date"]
        constraints = [
            models.CheckConstraint(
            condition=models.Q(current_qty__lte=models.F("initial_qty")),
            name="current_qty_lte_initial_qty",
            ),
            models.UniqueConstraint(
            fields=["product", "batch_code"],
            condition=~models.Q(batch_code=""),
            name="unique_product_batch_code",
        )]

    def clean(self):
            if not self.product_id:
                return
            error = expiry_rule_error(self.product.tracks_expiry, self.expiry_date)
            if error:
                raise ValidationError({"expiry_date": error})

    def _assert_transition(self, old, new):
        if new not in self.ALLOWED_TRANSITIONS.get(old, set()):
            raise InvalidStatusTransition(f"Cannot change status from '{old}' to '{new}'.")

    def save(self, *args, **kwargs):
        self.batch_code = self.batch_code.strip().upper()
        if self._state.adding and self.current_qty is None:
            self.current_qty = self.initial_qty
        if not self._state.adding:
            stored = type(self).objects.filter(pk=self.pk).values_list("status", flat=True).first()
            if stored is not None and stored != self.status:
                self._assert_transition(stored, self.status)
        super().save(*args, **kwargs)

    @property
    def full_name(self):
        if self.batch_code:
            return f"{self.product} {self.batch_code}"
        return f"{self.product} {self.received_date}"
    
    @property
    def expiring_soon(self):
        threshold = self.product.expiry_threshold
        if self.expiry_date is None or threshold is None:
            return False
        return (self.expiry_date - timezone.localdate()).days <= threshold
    
    def request_removal(self, user):
        self._assert_transition(self.status, self.Status.PENDING_REMOVAL)
        self.status = self.Status.PENDING_REMOVAL
        self.removal_requested_by = user
        self.removal_requested_at = timezone.now()
        self.removal_cancelled_by = None
        self.removal_cancelled_at = None
        self.save()

    def cancel_removal(self, user):
        self._assert_transition(self.status, self.Status.ACTIVE)
        self.status = self.Status.ACTIVE
        self.removal_cancelled_by = user
        self.removal_cancelled_at = timezone.now()
        self.save()

    def mark_removed(self, user):
        self._assert_transition(self.status, self.Status.REMOVED)
        self.status = self.Status.REMOVED
        self.removed_by = user
        self.removed_at = timezone.now()
        self.save()

    def mark_cleared(self, user):
        self._assert_transition(self.status, self.Status.CLEARED)
        self.status = self.Status.CLEARED
        self.cleared_by = user
        self.cleared_at = timezone.now()
        self.current_qty = 0
        self.save()

    def __str__(self):
        return self.full_name
    


