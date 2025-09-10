"""
API views for the scraper app
"""
import asyncio
import logging
from django.http import JsonResponse
from django.views.decorators.csrf import csrf_exempt
from django.utils.decorators import method_decorator
from django.views import View
from rest_framework.decorators import api_view, permission_classes
from rest_framework.permissions import AllowAny
from rest_framework.response import Response
from rest_framework import status
from .serializers import ProductSerializer, SearchRequestSerializer
from .scraper import ScraperService
from .models import Product

logger = logging.getLogger(__name__)


@api_view(['GET'])
@permission_classes([AllowAny])
def search_products(request):
    """
    Search for products on Google Shopping
    
    Query parameters:
    - query: Product search query (required)
    - max_results: Maximum number of results (default: 20, max: 100)
    """
    serializer = SearchRequestSerializer(data=request.query_params)
    
    if not serializer.is_valid():
        return Response(serializer.errors, status=status.HTTP_400_BAD_REQUEST)
    
    query = serializer.validated_data['query']
    max_results = serializer.validated_data['max_results']
    
    try:
        # Check if we have cached results
        scraper_service = ScraperService()
        cached_results = scraper_service.get_cached_results(query)
        
        if cached_results:
            logger.info(f"Returning cached results for query: {query}")
            return Response({
                'query': query,
                'results': cached_results,
                'total': len(cached_results),
                'cached': True
            })
        
        # Perform new search
        logger.info(f"Performing new search for query: {query}")
        
        # Run async search
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            products = loop.run_until_complete(
                scraper_service.search_and_save_products(query, max_results)
            )
        finally:
            loop.close()
        
        return Response({
            'query': query,
            'results': products,
            'total': len(products),
            'cached': False
        })
        
    except Exception as e:
        logger.error(f"Error searching products: {str(e)}")
        return Response(
            {'error': 'Failed to search products. Please try again.'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def get_product_history(request):
    """
    Get search history for a specific query
    """
    query = request.query_params.get('query', '').strip()
    
    if not query:
        return Response(
            {'error': 'Query parameter is required'},
            status=status.HTTP_400_BAD_REQUEST
        )
    
    try:
        products = Product.objects.filter(search_query__icontains=query).order_by('-created_at')
        serializer = ProductSerializer(products, many=True)
        
        return Response({
            'query': query,
            'results': serializer.data,
            'total': products.count()
        })
        
    except Exception as e:
        logger.error(f"Error getting product history: {str(e)}")
        return Response(
            {'error': 'Failed to get product history'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )


@api_view(['GET'])
@permission_classes([AllowAny])
def health_check(request):
    """
    Health check endpoint
    """
    return Response({
        'status': 'healthy',
        'service': 'Smart Shopping API',
        'version': '1.0.0'
    })


@api_view(['GET'])
@permission_classes([AllowAny])
def get_recent_searches(request):
    """
    Get recent search queries
    """
    try:
        from .models import ProductSearch
        from django.utils import timezone
        
        recent_searches = ProductSearch.objects.filter(
            expires_at__gt=timezone.now()
        ).order_by('-created_at')[:10]
        
        searches = []
        for search in recent_searches:
            searches.append({
                'query': search.query,
                'result_count': len(search.results) if search.results else 0,
                'created_at': search.created_at,
                'expires_at': search.expires_at
            })
        
        return Response({
            'recent_searches': searches,
            'total': len(searches)
        })
        
    except Exception as e:
        logger.error(f"Error getting recent searches: {str(e)}")
        return Response(
            {'error': 'Failed to get recent searches'},
            status=status.HTTP_500_INTERNAL_SERVER_ERROR
        )
