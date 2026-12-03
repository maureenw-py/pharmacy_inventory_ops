from django.urls import path
from .views import InventoryListView

urlpatterns = [
    path("list/", InventoryListView.as_view(), name="inventory-list"),
]