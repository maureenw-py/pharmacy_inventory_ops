from django.db.models import (
    BooleanField, Count, ExpressionWrapper, F, Min, Prefetch, Q, Sum,
)
from django.db.models.functions import Coalesce
from rest_framework import filters
from rest_framework.generics import ListAPIView
from .serializers import InventoryListSerializer
from rest_framework.permissions import IsAuthenticated
from .models import Batch, Product
from rest_framework.response import Response
from django.utils import timezone
from rest_framework.views import APIView
from rest_framework import status
from .serializers import (
    BarcodeQuerySerializer,
    BulkCategoryChangeSerializer,
    BulkDeleteSerializer,
    ProductCreateSerializer,
    ProductDetailSerializer,
    ProductImageSerializer,
    ProductImportSerializer,
    ProductUpdateSerializer,
    BatchCreateSerializer,
)
from django.db import IntegrityError
from django.shortcuts import get_object_or_404
from rest_framework.parsers import FormParser, MultiPartParser
from rest_framework.exceptions import ValidationError


def sellable_batches_queryset():
    today = timezone.localdate()
    return (
        Batch.objects.filter(
            Q(status=Batch.Status.ACTIVE),
            Q(expiry_date__isnull=True) | Q(expiry_date__gte=today),
        )
        .order_by(F("expiry_date").asc(nulls_last=True))
    )


def get_product_by_barcode(barcode):
    return (
        Product.objects.filter(barcode=barcode, is_active=True)
        .prefetch_related(
            Prefetch("batches", queryset=sellable_batches_queryset(), to_attr="sellable_batches")
        )
        .first()
    )

def products_with_sellable_batches():
    return Product.objects.prefetch_related(
        Prefetch("batches", queryset=sellable_batches_queryset(), to_attr="sellable_batches")
    )

def get_product_by_id(product_id):
    return get_object_or_404(products_with_sellable_batches(), pk=product_id)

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
    
class ProductBarcodeLookupView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request):
        query = BarcodeQuerySerializer(data=request.query_params)
        if not query.is_valid():
            return Response(
                {"message": "A valid barcode is required."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product = get_product_by_barcode(query.validated_data["code"])
        if product is None:
            return Response(
                {"message": "No product found for this barcode."},
                status=status.HTTP_404_NOT_FOUND,
            )

        return Response(ProductDetailSerializer(product, context={"request": request}).data)

class ProductCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = ProductCreateSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid product data.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            product = serializer.save()
        except IntegrityError:
            return Response(
                {"message": "A product with these details already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            ProductDetailSerializer(
                get_product_by_id(product.id), context={"request": request}
            ).data,
            status=status.HTTP_201_CREATED,
        )


class ProductReactivateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        if product.is_active:
            return Response(
                {"message": "This product is already active."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        product.is_active = True
        product.save(update_fields=["is_active"])

        return Response(ProductDetailSerializer(
                get_product_by_id(product.id), context={"request": request}
            ).data)
    
class ProductImageView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        old_name = product.image.name if product.image else None

        serializer = ProductImageSerializer(product, data=request.data)
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid image.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer.save()

        if old_name and old_name != product.image.name:
            product.image.storage.delete(old_name)

        return Response(
            ProductDetailSerializer(
                get_product_by_id(product.id), context={"request": request}
            ).data
        )

    def delete(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        if product.image:
            product.image.delete(save=True)

        return Response(
            ProductDetailSerializer(
                get_product_by_id(product.id), context={"request": request}
            ).data
        )
    
class BatchCreateView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        serializer = BatchCreateSerializer(data=request.data, context={"product": product})
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid batch data.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            serializer.save()
        except IntegrityError:
            return Response(
                {"message": "A batch with these details already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            ProductDetailSerializer(
                get_product_by_id(product.id), context={"request": request}
            ).data,
            status=status.HTTP_201_CREATED,
        )
    
class ProductDetailView(APIView):
    permission_classes = [IsAuthenticated]

    def get(self, request, pk):
        product = get_product_by_id(pk)
        return Response(ProductDetailSerializer(product, context={"request": request}).data)

    def patch(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        if not product.is_active:
            return Response(
                {"message": "This product is inactive. Reactivate it before editing."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        serializer = ProductUpdateSerializer(product, data=request.data, partial=True)
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid product data.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            serializer.save()
        except IntegrityError:
            return Response(
                {"message": "A product with these details already exists."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(
            ProductDetailSerializer(
                get_product_by_id(product.id), context={"request": request}
            ).data
        )

    def delete(self, request, pk):
        product = get_object_or_404(Product, pk=pk)
        if not product.is_active:
            return Response(
                {"message": "This product is already inactive."},
                status=status.HTTP_400_BAD_REQUEST,
            )

        has_stock = product.batches.filter(
            status=Batch.Status.ACTIVE, current_qty__gt=0
        ).exists()
        if has_stock:
            return Response(
                {"message": "This product still has stock and cannot be deleted."},
                status=status.HTTP_409_CONFLICT,
            )

        product.is_active = False
        product.save(update_fields=["is_active"])

        return Response(status=status.HTTP_204_NO_CONTENT)
    
class ProductBulkDeleteView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = BulkDeleteSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid bulk delete request.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        deleted = serializer.save()
        return Response({"deleted": deleted})


class ProductBulkCategoryView(APIView):
    permission_classes = [IsAuthenticated]

    def post(self, request):
        serializer = BulkCategoryChangeSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid bulk category request.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        updated = serializer.save()
        return Response({"updated": updated})


class ProductImportView(APIView):
    permission_classes = [IsAuthenticated]
    parser_classes = [MultiPartParser, FormParser]

    def post(self, request):
        serializer = ProductImportSerializer(data=request.data)
        if not serializer.is_valid():
            return Response(
                {"message": "Invalid file.", "errors": serializer.errors},
                status=status.HTTP_400_BAD_REQUEST,
            )

        try:
            result = serializer.save()
        except ValidationError as exc:
            return Response(
                {"message": "Import failed.", "errors": exc.detail},
                status=status.HTTP_400_BAD_REQUEST,
            )
        except IntegrityError:
            return Response(
                {"message": "Import failed due to conflicting product details."},
                status=status.HTTP_409_CONFLICT,
            )

        return Response(result, status=status.HTTP_201_CREATED)