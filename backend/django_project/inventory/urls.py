from django.urls import path
from . import views


urlpatterns = [
    path("inventory-form/", views.inventory_form, name="inventory-form"),
    path('health/', views.health, name='health'),
    path('ping/', views.ping, name='ping'),
    path('version/', views.version, name='version'),
    path('inventory/', views.inventory, name='inventory')
]