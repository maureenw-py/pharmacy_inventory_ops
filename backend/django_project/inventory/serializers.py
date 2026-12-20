from rest_framework import serializers
from decimal import Decimal

import csv
import io

from django.db import transaction
from django.utils import timezone
from rest_framework import serializers, status
from rest_framework.exceptions import APIException

from .models import Batch, Product, expiry_rule_error


PHARMA_CATEGORIES = {
    Product.Category.PRESCRIPTION,
    Product.Category.OTC,
    Product.Category.MEDICAL_SUPPLIES,
}

BULK_MAX_IDS = 100
IMPORT_MAX_FILE_SIZE = 2 * 1024 * 1024
IMPORT_MAX_ROWS = 1000
IMPORT_PRODUCT_COLUMNS = [
    "barcode",
    "sku",
    "name",
    "strength",
    "price",
    "category",
    "reorder_threshold",
    "is_pharma",
    "tracks_expiry",
]
IMPORT_BATCH_COLUMNS = [
    "batch_code",
    "initial_qty",
    "total_cost",
    "received_date",
    "expiry_date",
]


def normalize_barcode(value):
    return (value or "").strip() or None


def calculate_total_stock(batches):
    return sum(batch.current_qty or 0 for batch in batches)


def calculate_nearest_expiry(batches):
    dates = [batch.expiry_date for batch in batches if batch.expiry_date]
    return min(dates) if dates else None

def normalize_name(value):
    return " ".join(word[:1].upper() + word[1:] for word in (value or "").split())


def normalize_strength(value):
    return "".join((value or "").split()).lower()


def normalize_sku(value):
    return (value or "").strip().upper() or None

def validate_expiry_date(value):
        if value and value < timezone.localdate():
            raise serializers.ValidationError("Expiry date cannot be in the past.")
        return value

class ProductImageSerializer(serializers.ModelSerializer):
    class Meta:
        model = Product
        fields = ["image"]
        extra_kwargs = {"image": {"required": True, "allow_null": False}}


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
            "image",
            "reorder_threshold",
            "total_qty",
            "is_low_stock",
            "batch_count",
            "batch_code",
            "expiry_date",
            "expiring_soon",
            "batches",
            "tracks_expiry",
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

class BarcodeQuerySerializer(serializers.Serializer):
    code = serializers.CharField(max_length=120)


class BatchDetailSerializer(serializers.ModelSerializer):
    expiring_soon = serializers.ReadOnlyField()

    class Meta:
        model = Batch
        fields = [
            "id",
            "batch_code",
            "initial_qty",
            "current_qty",
            "received_date",
            "expiry_date",
            "expiring_soon",
            "status",
        ]


class ProductDetailSerializer(serializers.ModelSerializer):
    full_name = serializers.ReadOnlyField()
    category_display = serializers.CharField(source="get_category_display", read_only=True)
    total_stock = serializers.SerializerMethodField()
    is_low_stock = serializers.SerializerMethodField()
    nearest_expiry = serializers.SerializerMethodField()
    batches = BatchDetailSerializer(source="sellable_batches", many=True, read_only=True)

    class Meta:
        model = Product
        fields = [
            "id",
            "barcode",
            "sku",
            "name",
            "strength",
            "full_name",
            "category",
            "category_display",
            "price",
            "is_pharma",
            "tracks_expiry",
            "is_active",
            "image",
            "reorder_threshold",
            "total_stock",
            "is_low_stock",
            "nearest_expiry",
            "batches",
        ]

    def get_total_stock(self, obj):
        return calculate_total_stock(obj.sellable_batches)

    def get_is_low_stock(self, obj):
        return calculate_total_stock(obj.sellable_batches) <= obj.reorder_threshold

    def get_nearest_expiry(self, obj):
        return calculate_nearest_expiry(obj.sellable_batches)
    

class ProductConflict(APIException):
    status_code = status.HTTP_409_CONFLICT
    default_code = "conflict"

    def __init__(self, field, label, existing):
        message = f'{label} already belongs to "{existing.full_name}".'
        payload = {
            "message": message,
            "field": field,
            "can_reactivate": not existing.is_active,
        }
        if not existing.is_active:
            payload["message"] = f"{message} It is inactive and can be reactivated."
            payload["product_id"] = existing.id
        super().__init__(payload["message"])
        self.detail = payload


class BatchInputSerializer(serializers.Serializer):
    batch_code = serializers.CharField(max_length=80, required=False, allow_blank=True, default="")
    initial_qty = serializers.IntegerField(min_value=1)
    total_cost = serializers.DecimalField(max_digits=10, decimal_places=2, min_value=Decimal("0.01"))
    received_date = serializers.DateField(required=False)
    expiry_date = serializers.DateField(required=False, allow_null=True, validators=[validate_expiry_date])

    def validate_batch_code(self, value):
        return value.strip().upper()


class ProductCreateSerializer(serializers.ModelSerializer):
    barcode = serializers.CharField(max_length=120, required=False, allow_null=True, allow_blank=True)
    sku = serializers.CharField(max_length=40, required=False, allow_null=True, allow_blank=True)
    name = serializers.CharField(max_length=80)
    strength = serializers.CharField(max_length=30, required=False, allow_blank=True, default="")
    is_pharma = serializers.BooleanField(required=False)
    tracks_expiry = serializers.BooleanField(required=False)
    batch = BatchInputSerializer(required=False, write_only=True)

    class Meta:
        model = Product
        fields = [
            "barcode",
            "sku",
            "name",
            "strength",
            "price",
            "category",
            "reorder_threshold",
            "is_pharma",
            "tracks_expiry",
            "batch",
        ]

    def validate_barcode(self, value):
        barcode = normalize_barcode(value)
        if barcode is None:
            return None
        existing = Product.objects.filter(barcode=barcode).first()
        if existing:
            raise ProductConflict("barcode", "This barcode", existing)
        return barcode

    def validate_sku(self, value):
        sku = normalize_sku(value)
        if sku is None:
            return None
        existing = Product.objects.filter(sku=sku).first()
        if existing:
            raise ProductConflict("sku", "This SKU", existing)
        return sku

    def validate(self, attrs):
        name = normalize_name(attrs["name"])
        strength = normalize_strength(attrs.get("strength"))

        existing = Product.objects.filter(name__iexact=name, strength__iexact=strength).first()
        if existing:
            raise ProductConflict("name", "This name and strength combination", existing)

        attrs["name"] = name
        attrs["strength"] = strength

        category = attrs.get("category", Product.Category.OTHER)
        if "is_pharma" not in attrs:
            attrs["is_pharma"] = category in PHARMA_CATEGORIES

        batch = attrs.get("batch")
        if batch:
            error = expiry_rule_error(attrs.get("tracks_expiry", True), batch.get("expiry_date"))
            if error:
                raise serializers.ValidationError({"batch": {"expiry_date": error}})

        return attrs

    @transaction.atomic
    def create(self, validated_data):
        batch_data = validated_data.pop("batch", None)
        product = Product.objects.create(**validated_data)
        if batch_data:
            Batch.objects.create(product=product, **batch_data)
        return product
    
class BatchCreateSerializer(BatchInputSerializer):
    def validate(self, attrs):
        product = self.context["product"]

        if not product.is_active:
            raise serializers.ValidationError(
                {"product": "This product is inactive. Reactivate it before adding a batch."}
            )

        error = expiry_rule_error(product.tracks_expiry, attrs.get("expiry_date"))
        if error:
            raise serializers.ValidationError({"expiry_date": error})

        batch_code = attrs.get("batch_code")
        if batch_code and product.batches.filter(batch_code=batch_code).exists():
            raise serializers.ValidationError(
                {"batch_code": f'Batch code "{batch_code}" already exists for this product.'}
            )

        return attrs

    def create(self, validated_data):
        return Batch.objects.create(product=self.context["product"], **validated_data)


class ProductUpdateSerializer(serializers.ModelSerializer):
    barcode = serializers.CharField(max_length=120, required=False, allow_null=True, allow_blank=True)
    sku = serializers.CharField(max_length=40, required=False, allow_null=True, allow_blank=True)
    name = serializers.CharField(max_length=80, required=False)
    strength = serializers.CharField(max_length=30, required=False, allow_blank=True)
    is_pharma = serializers.BooleanField(required=False)
    tracks_expiry = serializers.BooleanField(required=False)

    class Meta:
        model = Product
        fields = [
            "barcode",
            "sku",
            "name",
            "strength",
            "price",
            "category",
            "reorder_threshold",
            "is_pharma",
            "tracks_expiry",
        ]

    def validate_barcode(self, value):
        barcode = normalize_barcode(value)
        if barcode is None:
            return None
        existing = Product.objects.filter(barcode=barcode).exclude(pk=self.instance.pk).first()
        if existing:
            raise ProductConflict("barcode", "This barcode", existing)
        return barcode

    def validate_sku(self, value):
        sku = normalize_sku(value)
        if sku is None:
            return None
        existing = Product.objects.filter(sku=sku).exclude(pk=self.instance.pk).first()
        if existing:
            raise ProductConflict("sku", "This SKU", existing)
        return sku

    def validate(self, attrs):
        if "name" in attrs or "strength" in attrs:
            name = normalize_name(attrs["name"]) if "name" in attrs else self.instance.name
            strength = (
                normalize_strength(attrs["strength"])
                if "strength" in attrs
                else self.instance.strength
            )
            existing = (
                Product.objects.filter(name__iexact=name, strength__iexact=strength)
                .exclude(pk=self.instance.pk)
                .first()
            )
            if existing:
                raise ProductConflict("name", "This name and strength combination", existing)
            if "name" in attrs:
                attrs["name"] = name
            if "strength" in attrs:
                attrs["strength"] = strength

        if "category" in attrs and "is_pharma" not in attrs:
            attrs["is_pharma"] = attrs["category"] in PHARMA_CATEGORIES

        new_tracks_expiry = attrs.get("tracks_expiry")
        if new_tracks_expiry is not None and new_tracks_expiry != self.instance.tracks_expiry:
            for batch in self.instance.batches.filter(status=Batch.Status.ACTIVE):
                error = expiry_rule_error(new_tracks_expiry, batch.expiry_date)
                if error:
                    raise serializers.ValidationError(
                        {"tracks_expiry": f'Batch "{batch.batch_code}" conflicts with this change. {error}'}
                    )

        return attrs

def build_import_payload(row):
    def clean(column):
        return (row.get(column) or "").strip()

    payload = {column: clean(column) for column in IMPORT_PRODUCT_COLUMNS if clean(column)}
    batch = {column: clean(column) for column in IMPORT_BATCH_COLUMNS if clean(column)}
    if batch:
        payload["batch"] = batch
    return payload


class BulkProductIdsSerializer(serializers.Serializer):
    ids = serializers.ListField(
        child=serializers.IntegerField(min_value=1),
        allow_empty=False,
        max_length=BULK_MAX_IDS,
    )

    def validate(self, attrs):
        ids = list(dict.fromkeys(attrs["ids"]))
        products = list(Product.objects.filter(pk__in=ids))

        missing = sorted(set(ids) - {product.pk for product in products})
        if missing:
            raise serializers.ValidationError({"ids": f"Products not found: {missing}."})

        inactive = sorted(product.pk for product in products if not product.is_active)
        if inactive:
            raise serializers.ValidationError({"ids": f"Products are inactive: {inactive}."})

        attrs["ids"] = ids
        attrs["products"] = products
        return attrs


class BulkDeleteSerializer(BulkProductIdsSerializer):
    def validate(self, attrs):
        attrs = super().validate(attrs)
        with_stock = sorted(
            set(
                Batch.objects.filter(
                    product_id__in=attrs["ids"],
                    status=Batch.Status.ACTIVE,
                    current_qty__gt=0,
                ).values_list("product_id", flat=True)
            )
        )
        if with_stock:
            raise serializers.ValidationError(
                {"ids": f"Products still have stock and cannot be deleted: {with_stock}."}
            )
        return attrs

    def create(self, validated_data):
        return Product.objects.filter(pk__in=validated_data["ids"]).update(is_active=False)


class BulkCategoryChangeSerializer(BulkProductIdsSerializer):
    category = serializers.ChoiceField(choices=Product.Category.choices)

    @transaction.atomic
    def create(self, validated_data):
        category = validated_data["category"]
        is_pharma = category in PHARMA_CATEGORIES
        products = validated_data["products"]
        for product in products:
            product.category = category
            product.is_pharma = is_pharma
        Product.objects.bulk_update(products, ["category", "is_pharma"])
        return len(products)


class ProductImportSerializer(serializers.Serializer):
    file = serializers.FileField()

    def validate_file(self, value):
        if not value.name.lower().endswith(".csv"):
            raise serializers.ValidationError("Only .csv files are allowed.")
        if value.size > IMPORT_MAX_FILE_SIZE:
            raise serializers.ValidationError("File is too large. Maximum size is 2 MB.")

        try:
            text = value.read().decode("utf-8-sig")
        except UnicodeDecodeError:
            raise serializers.ValidationError("File must be UTF-8 encoded.")

        reader = csv.DictReader(io.StringIO(text))
        if not reader.fieldnames:
            raise serializers.ValidationError("CSV file is empty.")
        reader.fieldnames = [header.strip().lower() for header in reader.fieldnames]

        rows = []
        for number, row in enumerate(reader, start=2):
            payload = build_import_payload(row)
            if not payload:
                continue
            rows.append((number, payload))
            if len(rows) > IMPORT_MAX_ROWS:
                raise serializers.ValidationError(
                    f"Too many rows. Maximum is {IMPORT_MAX_ROWS}."
                )

        if not rows:
            raise serializers.ValidationError("CSV file has no data rows.")
        return rows

    @transaction.atomic
    def create(self, validated_data):
        created = 0
        skipped = 0
        errors = []

        for number, payload in validated_data["file"]:
            row = ProductCreateSerializer(data=payload)
            try:
                is_valid = row.is_valid()
            except ProductConflict:
                skipped += 1
                continue
            if not is_valid:
                errors.append({"row": number, "errors": row.errors})
                continue
            row.save()
            created += 1

        if errors:
            raise serializers.ValidationError({"rows": errors})
        return {"created": created, "skipped": skipped}