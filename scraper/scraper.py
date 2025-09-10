"""
Google Shopping Scraper with async support and caching
"""
import asyncio
import aiohttp
import time
import re
from typing import List, Dict, Optional
from urllib.parse import quote_plus
from bs4 import BeautifulSoup
from django.core.cache import cache
from django.conf import settings
import logging

logger = logging.getLogger(__name__)


class GoogleShoppingScraper:
    """Async Google Shopping scraper with caching and rate limiting"""
    
    def __init__(self):
        self.base_url = "https://www.google.com/search"
        self.headers = {
            'User-Agent': settings.SCRAPER_SETTINGS['USER_AGENT'],
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate',
            'Connection': 'keep-alive',
        }
        self.semaphore = asyncio.Semaphore(settings.SCRAPER_SETTINGS['MAX_CONCURRENT_REQUESTS'])
        self.request_delay = settings.SCRAPER_SETTINGS['REQUEST_DELAY']
    
    async def search_products(self, query: str, max_results: int = 20) -> List[Dict]:
        """
        Search for products on Google Shopping with caching
        """
        # Check cache first
        cache_key = f"product_search:{query}:{max_results}"
        cached_result = cache.get(cache_key)
        if cached_result:
            logger.info(f"Cache hit for query: {query}")
            return cached_result
        
        logger.info(f"Scraping products for query: {query}")
        
        # Perform the search
        results = await self._scrape_products(query, max_results)
        
        # Cache the results
        cache.set(cache_key, results, settings.SCRAPER_SETTINGS['CACHE_TIMEOUT'])
        
        return results
    
    async def _scrape_products(self, query: str, max_results: int) -> List[Dict]:
        """Scrape products from Google Shopping"""
        search_url = self._build_search_url(query)
        
        async with self.semaphore:
            try:
                async with aiohttp.ClientSession(headers=self.headers) as session:
                    async with session.get(search_url) as response:
                        if response.status == 200:
                            html = await response.text()
                            return self._parse_products(html, query, max_results)
                        else:
                            logger.error(f"HTTP {response.status} for query: {query}")
                            return []
            except Exception as e:
                logger.error(f"Error scraping products for query '{query}': {str(e)}")
                return []
            finally:
                # Rate limiting
                await asyncio.sleep(self.request_delay)
    
    def _build_search_url(self, query: str) -> str:
        """Build Google Shopping search URL"""
        params = {
            'q': query,
            'tbm': 'shop',  # Google Shopping
            'hl': 'en',
            'gl': 'us',
            'num': '20'
        }
        
        query_string = '&'.join([f"{k}={quote_plus(v)}" for k, v in params.items()])
        return f"{self.base_url}?{query_string}"
    
    def _parse_products(self, html: str, query: str, max_results: int) -> List[Dict]:
        """Parse product information from HTML"""
        soup = BeautifulSoup(html, 'html.parser')
        products = []
        
        # Find product containers - Google Shopping uses specific div classes
        product_containers = soup.find_all('div', {'data-docid': True}) or \
                           soup.find_all('div', class_=re.compile(r'.*product.*', re.I)) or \
                           soup.find_all('div', {'jsname': re.compile(r'.*product.*', re.I)})
        
        if not product_containers:
            # Fallback: look for any divs that might contain product info
            product_containers = soup.find_all('div', class_=re.compile(r'.*item.*|.*card.*|.*result.*', re.I))
        
        for container in product_containers[:max_results]:
            try:
                product = self._extract_product_info(container, query)
                if product:
                    products.append(product)
            except Exception as e:
                logger.warning(f"Error parsing product container: {str(e)}")
                continue
        
        # If no products found with standard parsing, try alternative approach
        if not products:
            products = self._fallback_parse(html, query, max_results)
        
        return products
    
    def _extract_product_info(self, container, query: str) -> Optional[Dict]:
        """Extract product information from a container element"""
        try:
            # Extract product name
            name_elem = container.find(['h3', 'h4', 'a'], class_=re.compile(r'.*title.*|.*name.*', re.I))
            if not name_elem:
                name_elem = container.find(['h3', 'h4', 'a'])
            
            name = name_elem.get_text(strip=True) if name_elem else "Unknown Product"
            
            # Extract price
            price_elem = container.find(text=re.compile(r'\$[\d,]+\.?\d*'))
            price = None
            if price_elem:
                price_match = re.search(r'\$([\d,]+\.?\d*)', price_elem)
                if price_match:
                    try:
                        price = float(price_match.group(1).replace(',', ''))
                    except ValueError:
                        pass
            
            # Extract brand (often in the title or separate element)
            brand = self._extract_brand(name)
            
            # Extract weight (look for weight indicators)
            weight = self._extract_weight(name)
            
            # Extract URL
            url_elem = container.find('a', href=True)
            url = url_elem['href'] if url_elem else ""
            
            # Extract image URL
            img_elem = container.find('img', src=True)
            image_url = img_elem['src'] if img_elem else ""
            
            return {
                'name': name,
                'brand': brand,
                'price': price,
                'weight': weight,
                'url': url,
                'image_url': image_url,
                'source': 'Google Shopping',
                'search_query': query
            }
            
        except Exception as e:
            logger.warning(f"Error extracting product info: {str(e)}")
            return None
    
    def _extract_brand(self, name: str) -> str:
        """Extract brand from product name"""
        # Common brand patterns
        brand_patterns = [
            r'^([A-Z][a-zA-Z\s&]+?)\s+',  # Brand at start
            r'([A-Z][a-zA-Z\s&]+?)\s+[A-Z]',  # Brand in middle
        ]
        
        for pattern in brand_patterns:
            match = re.search(pattern, name)
            if match:
                brand = match.group(1).strip()
                if len(brand) > 2 and len(brand) < 50:  # Reasonable brand name length
                    return brand
        
        return ""
    
    def _extract_weight(self, name: str) -> str:
        """Extract weight information from product name"""
        weight_patterns = [
            r'(\d+(?:\.\d+)?)\s*(?:oz|ounce|lb|pound|kg|kilogram|g|gram)s?',
            r'(\d+(?:\.\d+)?)\s*(?:ml|milliliter|liter|l)',
        ]
        
        for pattern in weight_patterns:
            match = re.search(pattern, name, re.IGNORECASE)
            if match:
                return match.group(0).strip()
        
        return ""
    
    def _fallback_parse(self, html: str, query: str, max_results: int) -> List[Dict]:
        """Fallback parsing method when standard parsing fails"""
        soup = BeautifulSoup(html, 'html.parser')
        products = []
        
        # Look for any text that might be product names
        text_elements = soup.find_all(text=re.compile(r'.*' + re.escape(query) + r'.*', re.I))
        
        for i, text in enumerate(text_elements[:max_results]):
            if len(text.strip()) > 10:  # Reasonable product name length
                products.append({
                    'name': text.strip(),
                    'brand': '',
                    'price': None,
                    'weight': '',
                    'url': '',
                    'image_url': '',
                    'source': 'Google Shopping',
                    'search_query': query
                })
        
        return products


class ScraperService:
    """Service class for managing scraping operations"""
    
    def __init__(self):
        self.scraper = GoogleShoppingScraper()
    
    async def search_and_save_products(self, query: str, max_results: int = 20) -> List[Dict]:
        """Search for products and save to database"""
        from .models import Product, ProductSearch
        from django.utils import timezone
        from datetime import timedelta
        
        # Search for products
        products = await self.scraper.search_products(query, max_results)
        
        if products:
            # Save search results to cache
            expires_at = timezone.now() + timedelta(minutes=settings.SCRAPER_SETTINGS['CACHE_TIMEOUT'] // 60)
            ProductSearch.objects.create(
                query=query,
                results=products,
                expires_at=expires_at
            )
            
            # Save individual products
            for product_data in products:
                Product.objects.create(**product_data)
        
        return products
    
    def get_cached_results(self, query: str) -> Optional[List[Dict]]:
        """Get cached search results"""
        from .models import ProductSearch
        from django.utils import timezone
        
        try:
            search = ProductSearch.objects.filter(
                query=query,
                expires_at__gt=timezone.now()
            ).order_by('-created_at').first()
            
            return search.results if search else None
        except Exception as e:
            logger.error(f"Error getting cached results: {str(e)}")
            return None
