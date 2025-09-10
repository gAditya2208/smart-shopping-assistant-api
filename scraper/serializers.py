"""
Serializers for the scraper app
"""
from rest_framework import serializers
from .models import Product, ProductSearch


class ProductSerializer(serializers.ModelSerializer):
    """Serializer for Product model"""
    
    class Meta:
        model = Product
        fields = ['id', 'name', 'brand', 'price', 'weight', 'url', 'image_url', 'source', 'search_query', 'created_at']
        read_only_fields = ['id', 'created_at']


class ProductSearchSerializer(serializers.ModelSerializer):
    """Serializer for ProductSearch model"""
    
    class Meta:
        model = ProductSearch
        fields = ['id', 'query', 'results', 'created_at', 'expires_at']
        read_only_fields = ['id', 'created_at', 'expires_at']


class SearchRequestSerializer(serializers.Serializer):
    """Serializer for search requests"""
    query = serializers.CharField(max_length=500, help_text="Product search query")
    max_results = serializers.IntegerField(default=20, min_value=1, max_value=100, help_text="Maximum number of results to return")
    
    def validate_query(self, value):
        """Validate search query"""
        if not value or not value.strip():
            raise serializers.ValidationError("Search query cannot be empty")
        return value.strip()
