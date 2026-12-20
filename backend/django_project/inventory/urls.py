from django.urls import path
from .views import (
    ProductBarcodeLookupView,
    ProductCreateView,
    ProductReactivateView,
    InventoryListView,
    ProductImageView,
    BatchCreateView,
    ProductDetailView,
    ProductBulkDeleteView,
    ProductBulkCategoryView,
    ProductImportView
)

urlpatterns = [
    path("list/", InventoryListView.as_view(), name="inventory-list"),
    path("products/barcode/", ProductBarcodeLookupView.as_view(), name="product-barcode-lookup"),
    path("products/", ProductCreateView.as_view(), name="product-create"),
    path("products/<int:pk>/reactivate/", ProductReactivateView.as_view(), name="product-reactivate"),
    path("products/<int:pk>/image/", ProductImageView.as_view(), name="product-image"),
    path("products/<int:pk>/batches/", BatchCreateView.as_view(), name="batch-create"),
    path("products/<int:pk>/", ProductDetailView.as_view(), name="product-detail"),
    path("products/bulk-delete/", ProductBulkDeleteView.as_view(), name="product-bulk-delete"),
path("products/bulk-category/", ProductBulkCategoryView.as_view(), name="product-bulk-category"),
path("products/import/", ProductImportView.as_view(), name="product-import"),
]