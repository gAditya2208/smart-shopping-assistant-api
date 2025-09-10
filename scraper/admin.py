"""
Admin configuration for scraper app
"""
from django.contrib import admin
from .models import Product, ProductSearch


@admin.register(Product)
class ProductAdmin(admin.ModelAdmin):
    list_display = ['name', 'brand', 'price', 'source', 'search_query', 'created_at']
    list_filter = ['source', 'brand', 'created_at']
    search_fields = ['name', 'brand', 'search_query']
    readonly_fields = ['created_at']
    ordering = ['-created_at']


@admin.register(ProductSearch)
class ProductSearchAdmin(admin.ModelAdmin):
    list_display = ['query', 'result_count', 'created_at', 'expires_at']
    list_filter = ['created_at', 'expires_at']
    search_fields = ['query']
    readonly_fields = ['created_at', 'expires_at']
    ordering = ['-created_at']
    
    def result_count(self, obj):
        return len(obj.results) if obj.results else 0
    result_count.short_description = 'Result Count'
