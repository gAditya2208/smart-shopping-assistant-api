"""
URL configuration for scraper app
"""
from django.urls import path
from . import views

urlpatterns = [
    path('search/', views.search_products, name='search_products'),
    path('history/', views.get_product_history, name='product_history'),
    path('recent/', views.get_recent_searches, name='recent_searches'),
    path('health/', views.health_check, name='health_check'),
]
