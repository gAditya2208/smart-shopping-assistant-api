from django.db import models
from django.utils import timezone


class ProductSearch(models.Model):
    """Model to store search queries and results for caching"""
    query = models.CharField(max_length=500)
    results = models.JSONField()
    created_at = models.DateTimeField(default=timezone.now)
    expires_at = models.DateTimeField()
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['query']),
            models.Index(fields=['expires_at']),
        ]
    
    def __str__(self):
        return f"Search: {self.query[:50]}..."


class Product(models.Model):
    """Model to store individual product information"""
    name = models.CharField(max_length=500)
    brand = models.CharField(max_length=200, blank=True)
    price = models.DecimalField(max_digits=10, decimal_places=2, null=True, blank=True)
    weight = models.CharField(max_length=100, blank=True)
    url = models.URLField(max_length=1000)
    image_url = models.URLField(max_length=1000, blank=True)
    source = models.CharField(max_length=100, default='Google Shopping')
    search_query = models.CharField(max_length=500)
    created_at = models.DateTimeField(default=timezone.now)
    
    class Meta:
        ordering = ['-created_at']
        indexes = [
            models.Index(fields=['search_query']),
            models.Index(fields=['name']),
        ]
    
    def __str__(self):
        return f"{self.brand} {self.name}" if self.brand else self.name
