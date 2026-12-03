from django.urls import path
from .views import LowStockView, ExpiredStockDashboardView, TodayRevenueView, RevenueChartView, LowStockCountView, ExpiredCountView


urlpatterns = [
    path("dashboard/revenue/today/", TodayRevenueView.as_view(), name="dashboard-revenue-today"),
    path("dashboard/low-stock/count/", LowStockCountView.as_view(), name="dashboard-low-stock-count"),
    path("dashboard/expiry/count/", ExpiredCountView.as_view(), name="dashboard-expiry-count"),
    path("dashboard/low-stock/", LowStockView.as_view(), name="dashboard-low-stock"),
    path("dashboard/expiry/", ExpiredStockDashboardView.as_view(), name="dashboard-expiry"),
    path("dashboard/revenue/chart/", RevenueChartView.as_view(), name="dashboard-revenue-chart"),
]
