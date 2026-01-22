import streamlit as st
import openai
import requests
import json
from typing import Dict, List, Optional, Tuple
import re
from datetime import datetime, timedelta
import os
from dotenv import load_dotenv
from dataclasses import dataclass, asdict
from urllib.parse import urlparse, quote, urljoin
import time
from bs4 import BeautifulSoup
import concurrent.futures
import html
import logging
from fake_useragent import UserAgent
import random

# Setup logging
logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# Load environment variables
load_dotenv()

# ============ CONFIGURATION ============
st.set_page_config(
    page_title="Asset Tracing AI - Financial Investigation",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Professional styling
st.markdown("""
<style>
.asset-card {
    background: white;
    border-left: 4px solid #667eea;
    padding: 15px;
    margin: 10px 0;
    border-radius: 8px;
    box-shadow: 0 2px 4px rgba(0,0,0,0.1);
}
.money-trail {
    background: #fff3cd;
    border-left: 4px solid #ffc107;
    padding: 12px;
    margin: 8px 0;
    border-radius: 4px;
}
.entity-badge {
    background: #e3f2fd;
    color: #1976d2;
    padding: 4px 12px;
    border-radius: 15px;
    display: inline-block;
    margin: 3px;
    font-size: 0.85em;
    font-weight: 500;
}
.amount-highlight {
    background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
    color: white;
    padding: 6px 15px;
    border-radius: 20px;
    font-weight: bold;
    display: inline-block;
    margin: 5px;
    font-size: 1.1em;
}
.source-chip {
    background: #e8f5e9;
    color: #2e7d32;
    padding: 3px 10px;
    border-radius: 12px;
    font-size: 0.75em;
    display: inline-block;
    margin: 2px;
    border: 1px solid #81c784;
}
.investigation-note {
    background: #f3e5f5;
    border-left: 4px solid #9c27b0;
    padding: 10px 15px;
    margin: 8px 0;
    border-radius: 0 4px 4px 0;
    font-style: italic;
}
.property-detail {
    background: #fce4ec;
    padding: 10px;
    margin: 5px 0;
    border-radius: 6px;
}
</style>
""", unsafe_allow_html=True)

# ============ SPECIALIZED SCRAPERS ============

class IndianAssetTracer:
    """Specialized scraper for Indian asset and financial data"""
    
    def __init__(self):
        self.ua = UserAgent()
        self.session = requests.Session()
        self.update_headers()
        
        # Critical data sources for asset tracing
        self.data_sources = {
            # Corporate & Company Data
            'mca': 'https://www.mca.gov.in/mcafoportal/companyLLPMasterData.html',
            'bse': 'https://www.bseindia.com',
            'nse': 'https://www.nseindia.com',
            'moneycontrol_companies': 'https://www.moneycontrol.com/india/stockpricequote/',
            
            # Property & Land Records
            'maharashtra_land': 'https://mahabhulekh.maharashtra.gov.in',
            'karnataka_land': 'https://landrecords.karnataka.gov.in',
            'delhi_land': 'https://dlrc.delhi.gov.in',
            
            # Court & Legal Documents
            'indiankanoon': 'https://indiankanoon.org',
            'supremecourt': 'https://main.sci.gov.in',
            'nclt': 'https://nclt.gov.in',
            'nclat': 'https://nclat.nic.in',
            
            # Government Investigation Portals
            'ed_press': 'https://enforcementdirectorate.gov.in',
            'sebi_orders': 'https://www.sebi.gov.in/sebiweb/other/OtherAction.do?doRecognised=yes',
            'rbi_defaulters': 'https://www.rbi.org.in',
            'sfio': 'https://www.mca.gov.in/MinistryV2/seriousfraud.html',
            
            # News & Investigation Reports
            'et': 'https://economictimes.indiatimes.com',
            'livemint': 'https://www.livemint.com',
            'moneycontrol': 'https://www.moneycontrol.com',
            'business_standard': 'https://www.business-standard.com',
            'thehindu': 'https://www.thehindu.com',
            
            # Financial Intelligence
            'taxscan': 'https://www.taxscan.in',
            'barandbench': 'https://www.barandbench.com',
            'livelaw': 'https://www.livelaw.in'
        }
    
    def update_headers(self):
        """Rotate user agents"""
        self.headers = {
            'User-Agent': self.ua.random,
            'Accept': 'text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8',
            'Accept-Language': 'en-US,en;q=0.5',
            'Accept-Encoding': 'gzip, deflate, br',
            'Connection': 'keep-alive',
            'Upgrade-Insecure-Requests': '1'
        }
        self.session.headers.update(self.headers)
    
    def scrape_url(self, url: str, context: str = "") -> Optional[Dict]:
        """Smart scraping with context awareness"""
        try:
            self.update_headers()
            time.sleep(random.uniform(1, 2))
            
            response = self.session.get(url, timeout=20, allow_redirects=True)
            response.raise_for_status()
            
            # Handle encoding
            if response.encoding is None or response.encoding == 'ISO-8859-1':
                response.encoding = 'utf-8'
            
            soup = BeautifulSoup(response.content, 'html.parser', from_encoding='utf-8')
            
            # Remove noise
            for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe']):
                tag.decompose()
            
            # Extract content
            content = self._extract_relevant_content(soup, context)
            
            # Extract structured data
            structured_data = self._extract_structured_asset_data(soup, response.text)
            
            return {
                'url': url,
                'title': self._get_title(soup),
                'content': content,
                'structured_data': structured_data,
                'source_type': self._identify_source_type(url),
                'scraped_at': datetime.now().isoformat()
            }
            
        except Exception as e:
            logger.error(f"Scraping failed for {url}: {str(e)}")
            return None
    
    def _get_title(self, soup) -> str:
        """Extract title"""
        if soup.title and soup.title.string:
            return soup.title.string.strip()
        h1 = soup.find('h1')
        if h1:
            return h1.get_text().strip()
        return "Document"
    
    def _extract_relevant_content(self, soup, context: str) -> str:
        """Extract relevant content based on context"""
        # Try to find main content areas
        main_selectors = ['article', 'main', '.content', '.article-content', '#content']
        main_content = None
        
        for selector in main_selectors:
            try:
                if selector.startswith('.') or selector.startswith('#'):
                    main_content = soup.select_one(selector)
                else:
                    main_content = soup.find(selector)
                if main_content:
                    break
            except:
                continue
        
        if not main_content:
            main_content = soup.find('body') or soup
        
        # Get text
        text = main_content.get_text(separator=' ', strip=True)
        text = re.sub(r'\s+', ' ', text)
        
        return text[:15000]  # Limit size
    
    def _extract_structured_asset_data(self, soup, html_text: str) -> Dict:
        """Extract structured asset information"""
        data = {
            'amounts': [],
            'companies': [],
            'properties': [],
            'bank_accounts': [],
            'directors': [],
            'addresses': [],
            'case_numbers': [],
            'dates': []
        }
        
        text = soup.get_text()
        
        # Extract Indian currency amounts (comprehensive patterns)
        amount_patterns = [
            r'₹\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|crores|lakh|lakhs|million|billion|cr|lk|L|Cr))?',
            r'Rs\.?\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|crores|lakh|lakhs|million|billion|cr|lk))?',
            r'INR\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|crores|lakh|lakhs|million|billion))?',
            r'[\d,]+(?:\.\d+)?\s*(?:crore|crores|lakh|lakhs)\s*(?:rupees|₹|Rs\.?)?',
            r'USD\s*[\d,]+(?:\.\d+)?(?:\s*(?:million|billion))?',
            r'\$\s*[\d,]+(?:\.\d+)?(?:\s*(?:million|billion))?'
        ]
        
        for pattern in amount_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['amounts'].extend(matches)
        
        # Extract company names
        company_patterns = [
            r'\b[A-Z][A-Za-z\s&]+(?:Pvt\.?\s*Ltd\.?|Limited|Ltd\.?|Private Limited|Pvt\s*Ltd|Inc\.?|Corporation|Corp\.?|LLP|Group)\b',
            r'\b(?:M/s\.?|Messrs\.?)\s+[A-Z][A-Za-z\s&]+\b'
        ]
        
        for pattern in company_patterns:
            matches = re.findall(pattern, text)
            data['companies'].extend(matches)
        
        # Extract director/person names
        name_patterns = [
            r'\b(?:Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?|Dr\.?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b',
            r'\b[A-Z][a-z]+\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)?\s*,\s*(?:Director|MD|CEO|Chairman|Partner|Promoter)\b'
        ]
        
        for pattern in name_patterns:
            matches = re.findall(pattern, text)
            data['directors'].extend(matches)
        
        # Extract property details
        property_patterns = [
            r'(?:Plot|Flat|House|Apartment|Villa|Bungalow|Office|Shop|Land)\s+(?:No\.?|Number)?\s*[A-Z0-9/-]+',
            r'(?:Survey|Plot|Khasra|Khata)\s+(?:No\.?|Number)?\s*[\d/-]+',
            r'\d+\s+sq\.?\s*(?:ft|feet|meter|metres|yard)',
            r'(?:valued at|worth|estimated)\s+₹?\s*[\d,]+(?:\s*(?:crore|lakh))?'
        ]
        
        for pattern in property_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['properties'].extend(matches)
        
        # Extract bank account references
        bank_patterns = [
            r'(?:Account|A/c|Acc)\s+(?:No\.?|Number)?\s*[\dX-]+',
            r'(?:IFSC|IFSC Code)\s*:?\s*[A-Z]{4}0[A-Z0-9]{6}',
            r'\b(?:State Bank of India|SBI|HDFC Bank|ICICI Bank|Axis Bank|PNB|Bank of Baroda|Canara Bank|Union Bank)\b'
        ]
        
        for pattern in bank_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['bank_accounts'].extend(matches)
        
        # Extract case numbers
        case_patterns = [
            r'(?:FIR|RC|ECIR|CC|Case|Complaint)\s+(?:No\.?|Number)?\s*[\dA-Z/-]+',
            r'(?:CBI|ED|SFIO|EOW|ACB)\s+(?:Case|RC|FIR)\s+(?:No\.?)?\s*[\dA-Z/-]+',
            r'\d{1,4}/\d{4}(?:/[A-Z]+)?'
        ]
        
        for pattern in case_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['case_numbers'].extend(matches)
        
        # Extract dates
        date_patterns = [
            r'\b\d{1,2}[-/]\d{1,2}[-/]\d{2,4}\b',
            r'\b(?:January|February|March|April|May|June|July|August|September|October|November|December)\s+\d{1,2},?\s+\d{4}\b',
            r'\b\d{1,2}\s+(?:Jan|Feb|Mar|Apr|May|Jun|Jul|Aug|Sep|Oct|Nov|Dec)[a-z]*\s+\d{4}\b'
        ]
        
        for pattern in date_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['dates'].extend(matches)
        
        # Extract addresses
        address_patterns = [
            r'\b\d+[A-Za-z]?,?\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+)*,\s+(?:Mumbai|Delhi|Bangalore|Kolkata|Chennai|Hyderabad|Pune|Ahmedabad|Surat|Jaipur|Lucknow|Kanpur|Nagpur|Indore|Thane|Bhopal|Visakhapatnam|Pimpri|Patna|Vadodara|Ghaziabad|Ludhiana|Agra|Nashik|Faridabad|Meerut|Rajkot|Kalyan|Vasai|Varanasi|Srinagar|Aurangabad|Dhanbad|Amritsar|Navi Mumbai|Allahabad|Ranchi|Howrah|Coimbatore|Jabalpur|Gwalior|Vijayawada|Jodhpur|Madurai|Raipur|Kota)\b'
        ]
        
        for pattern in address_patterns:
            matches = re.findall(pattern, text)
            data['addresses'].extend(matches)
        
        # Deduplicate and clean
        for key in data:
            if isinstance(data[key], list):
                # Remove duplicates while preserving order
                seen = set()
                unique = []
                for item in data[key]:
                    item_clean = item.strip()
                    if item_clean and item_clean not in seen:
                        seen.add(item_clean)
                        unique.append(item_clean)
                data[key] = unique[:50]  # Limit to 50 items per category
        
        return data
    
    def _identify_source_type(self, url: str) -> str:
        """Identify the type of source"""
        domain = urlparse(url).netloc.lower()
        
        if 'mca.gov.in' in domain:
            return 'Corporate Registry'
        elif 'indiankanoon.org' in domain or 'sci.gov.in' in domain or 'nclt' in domain:
            return 'Legal/Court'
        elif 'sebi.gov.in' in domain or 'rbi.org.in' in domain:
            return 'Regulatory'
        elif 'enforcementdirectorate.gov.in' in domain or 'cbi.gov.in' in domain:
            return 'Investigation Agency'
        elif any(news in domain for news in ['economictimes', 'livemint', 'moneycontrol', 'business-standard', 'thehindu']):
            return 'Financial News'
        elif 'taxscan' in domain or 'barandbench' in domain or 'livelaw' in domain:
            return 'Legal News'
        else:
            return 'General'


class EnhancedSearchEngine:
    """Advanced search with SERPAPI"""
    
    def __init__(self, api_key: str):
        self.api_key = api_key or os.getenv("SERPAPI_KEY")
        self.base_url = "https://serpapi.com/search"
        self.scraper = IndianAssetTracer()
    
    def deep_asset_search(self, query: str, focus: str = "comprehensive") -> Dict:
        """
        Perform deep asset tracing search
        
        Args:
            query: Search query (person/company name)
            focus: 'comprehensive', 'properties', 'companies', 'bank_accounts', 'legal'
        """
        results = {
            'search_results': [],
            'scraped_content': [],
            'query': query,
            'focus': focus,
            'timestamp': datetime.now().isoformat()
        }
        
        # Generate targeted search queries
        search_queries = self._generate_asset_queries(query, focus)
        
        st.markdown(f'<div class="investigation-note">🔍 Executing {len(search_queries)} targeted searches for asset tracing...</div>', unsafe_allow_html=True)
        
        # Execute searches
        for sq in search_queries[:6]:  # Limit to 6 searches
            search_results = self._execute_search(sq)
            results['search_results'].extend(search_results)
            time.sleep(1)
        
        # Extract important URLs
        urls_to_scrape = self._prioritize_urls(results['search_results'])
        
        if urls_to_scrape:
            st.markdown(f'<div class="investigation-note">🌐 Deep scraping {len(urls_to_scrape)} priority sources...</div>', unsafe_allow_html=True)
            
            # Scrape concurrently
            scraped = self._scrape_concurrently(urls_to_scrape, query)
            results['scraped_content'] = scraped
        
        return results
    
    def _generate_asset_queries(self, query: str, focus: str) -> List[str]:
        """Generate targeted search queries for asset tracing"""
        queries = [query]
        
        base_terms = {
            'comprehensive': [
                f'{query} assets seized',
                f'{query} properties attached',
                f'{query} bank accounts frozen',
                f'{query} company ownership',
                f'{query} ED investigation',
                f'{query} SEBI order',
                f'{query} court case assets',
                f'{query} money trail'
            ],
            'properties': [
                f'{query} property details',
                f'{query} real estate holdings',
                f'{query} land records',
                f'{query} benami property',
                f'{query} luxury properties'
            ],
            'companies': [
                f'{query} company director',
                f'{query} shell companies',
                f'{query} corporate holdings',
                f'{query} MCA records',
                f'{query} subsidiary companies'
            ],
            'bank_accounts': [
                f'{query} bank accounts',
                f'{query} foreign accounts',
                f'{query} suspicious transactions',
                f'{query} money laundering'
            ],
            'legal': [
                f'{query} court orders',
                f'{query} legal cases',
                f'{query} chargesheet',
                f'{query} conviction',
                f'{query} attachment orders'
            ]
        }
        
        queries.extend(base_terms.get(focus, base_terms['comprehensive']))
        
        # Add site-specific searches
        priority_sites = [
            'site:indiankanoon.org',
            'site:sebi.gov.in',
            'site:enforcementdirectorate.gov.in',
            'site:economictimes.indiatimes.com',
            'site:moneycontrol.com'
        ]
        
        for site in priority_sites[:3]:
            queries.append(f'{query} {site}')
        
        return queries
    
    def _execute_search(self, query: str) -> List[Dict]:
        """Execute SERPAPI search"""
        if not self.api_key:
            return []
        
        try:
            params = {
                'q': query,
                'api_key': self.api_key,
                'num': 15,
                'engine': 'google',
                'hl': 'en',
                'gl': 'in',
                'google_domain': 'google.co.in'
            }
            
            response = requests.get(self.base_url, params=params, timeout=15)
            
            if response.status_code == 200:
                data = response.json()
                return self._parse_search_results(data)
            
        except Exception as e:
            logger.error(f"Search error: {str(e)}")
        
        return []
    
    def _parse_search_results(self, data: Dict) -> List[Dict]:
        """Parse search results"""
        results = []
        
        for item in data.get('organic_results', []):
            if item.get('link'):
                results.append({
                    'title': item.get('title', ''),
                    'link': item.get('link'),
                    'snippet': item.get('snippet', ''),
                    'source': urlparse(item['link']).netloc
                })
        
        for item in data.get('news_results', []):
            if item.get('link'):
                results.append({
                    'title': item.get('title', ''),
                    'link': item.get('link'),
                    'snippet': item.get('snippet', ''),
                    'source': urlparse(item['link']).netloc
                })
        
        return results
    
    def _prioritize_urls(self, results: List[Dict]) -> List[str]:
        """Prioritize URLs for scraping"""
        priority_domains = [
            'indiankanoon.org',
            'sebi.gov.in',
            'rbi.org.in',
            'enforcementdirectorate.gov.in',
            'mca.gov.in',
            'nclt.gov.in',
            'economictimes.indiatimes.com',
            'livemint.com',
            'moneycontrol.com',
            'business-standard.com',
            'thehindu.com',
            'barandbench.com',
            'livelaw.in',
            'taxscan.in'
        ]
        
        prioritized = []
        seen = set()
        
        # First pass: priority domains
        for result in results:
            url = result['link']
            if url in seen:
                continue
            for domain in priority_domains:
                if domain in url:
                    prioritized.append(url)
                    seen.add(url)
                    break
        
        # Second pass: other unique URLs
        for result in results:
            url = result['link']
            if url not in seen and len(prioritized) < 20:
                prioritized.append(url)
                seen.add(url)
        
        return prioritized[:15]
    
    def _scrape_concurrently(self, urls: List[str], context: str) -> List[Dict]:
        """Scrape URLs concurrently"""
        scraped = []
        
        with concurrent.futures.ThreadPoolExecutor(max_workers=5) as executor:
            future_to_url = {
                executor.submit(self.scraper.scrape_url, url, context): url 
                for url in urls
            }
            
            for future in concurrent.futures.as_completed(future_to_url):
                try:
                    result = future.result(timeout=15)
                    if result and result.get('content'):
                        scraped.append(result)
                except Exception as e:
                    logger.error(f"Scraping error: {str(e)}")
        
        return scraped


class AssetTracingAI:
    """AI-powered asset tracing analysis"""
    
    def __init__(self, openai_key: str, search_engine: EnhancedSearchEngine):
        self.client = openai.OpenAI(api_key=openai_key or os.getenv("OPENAI_API_KEY"))
        self.search_engine = search_engine
        self.model = "gpt-4-turbo-preview"
    
    def trace_assets(self, query: str, focus: str = "comprehensive") -> Dict:
        """Main asset tracing function"""
        
        st.markdown('<div class="investigation-note">🔎 Initiating deep asset tracing investigation...</div>', unsafe_allow_html=True)
        
        # Step 1: Deep search
        search_data = self.search_engine.deep_asset_search(query, focus)
        
        # Step 2: Analyze data
        with st.spinner("📊 Analyzing financial data and asset patterns..."):
            analysis = self._analyze_asset_data(search_data)
        
        # Step 3: Generate comprehensive report
        with st.spinner("📝 Preparing detailed asset tracing report..."):
            report = self._generate_asset_report(analysis, search_data, query)
        
        return {
            'query': query,
            'focus': focus,
            'analysis': analysis,
            'report': report,
            'raw_data': search_data,
            'timestamp': datetime.now().isoformat()
        }
    
    def _analyze_asset_data(self, search_data: Dict) -> Dict:
        """Analyze scraped data for assets"""
        analysis = {
            'total_amounts': [],
            'companies': [],
            'properties': [],
            'bank_accounts': [],
            'key_individuals': [],
            'legal_cases': [],
            'timeline': [],
            'asset_summary': {},
            'red_flags': [],
            'connections': []
        }
        
        # Aggregate from all scraped sources
        for content in search_data.get('scraped_content', []):
            structured = content.get('structured_data', {})
            
            # Amounts
            if structured.get('amounts'):
                analysis['total_amounts'].extend(structured['amounts'])
            
            # Companies
            if structured.get('companies'):
                for company in structured['companies']:
                    if len(company) > 5:  # Filter noise
                        analysis['companies'].append({
                            'name': company,
                            'source': content.get('source_type', 'Unknown'),
                            'url': content.get('url', '')
                        })
            
            # Properties
            if structured.get('properties'):
                for prop in structured['properties']:
                    if len(prop) > 5:
                        analysis['properties'].append({
                            'description': prop,
                            'source': content.get('source_type', 'Unknown'),
                            'url': content.get('url', '')
                        })
            
            # Bank accounts
            if structured.get('bank_accounts'):
                analysis['bank_accounts'].extend(structured['bank_accounts'])
            
            # Individuals
            if structured.get('directors'):
                analysis['key_individuals'].extend(structured['directors'])
            
            # Legal cases
            if structured.get('case_numbers'):
                for case in structured['case_numbers']:
                    analysis['legal_cases'].append({
                        'case_id': case,
                        'source': content.get('source_type', 'Unknown'),
                        'url': content.get('url', '')
                    })
        
        # Deduplicate
        analysis['total_amounts'] = list(set(analysis['total_amounts']))[:30]
        analysis['key_individuals'] = list(set(analysis['key_individuals']))[:20]
        analysis['bank_accounts'] = list(set(analysis['bank_accounts']))[:15]
        
        # Calculate total exposure (attempt to sum amounts)
        analysis['asset_summary'] = self._calculate_asset_summary(analysis['total_amounts'])
        
        return analysis
    
    def _calculate_asset_summary(self, amounts: List[str]) -> Dict:
        """Calculate total asset exposure"""
        summary = {
            'total_crores': 0,
            'total_lakhs': 0,
            'foreign_currency': [],
            'largest_amounts': []
        }
        
        for amount in amounts[:20]:
            # Parse crores
            crore_match = re.search(r'([\d,]+(?:\.\d+)?)\s*(?:crore|cr)', amount, re.IGNORECASE)
            if crore_match:
                try:
                    value = float(crore_match.group(1).replace(',', ''))
                    summary['total_crores'] += value
                    summary['largest_amounts'].append(f"₹{value} crore")
                except:
                    pass
            
            # Parse lakhs
            lakh_match = re.search(r'([\d,]+(?:\.\d+)?)\s*(?:lakh|lk)', amount, re.IGNORECASE)
            if lakh_match:
                try:
                    value = float(lakh_match.group(1).replace(',', ''))
                    summary['total_lakhs'] += value
                except:
                    pass
            
            # Parse foreign currency - FIXED LINE 726
            usd_match = re.search(r'\$?\s*([\d,]+(?:\.\d+)?)\s*(?:million|billion)?', amount, re.IGNORECASE)
            if ('USD' in amount or '$' in amount) and usd_match:
                summary['foreign_currency'].append(amount)
        
        summary['largest_amounts'] = sorted(set(summary['largest_amounts']), reverse=True)[:10]
        
        return summary
    
    def _generate_asset_report(self, analysis: Dict, search_data: Dict, query: str) -> str:
        """Generate comprehensive asset tracing report using AI"""
        
        # Build detailed context
        context = f"""
You are an expert financial investigator analyzing asset tracing data for: {query}

INVESTIGATION DATA SUMMARY:
- Total sources analyzed: {len(search_data.get('scraped_content', []))}
- Amounts found: {len(analysis['total_amounts'])}
- Companies identified: {len(analysis['companies'])}
- Properties traced: {len(analysis['properties'])}
- Bank accounts: {len(analysis['bank_accounts'])}
- Legal cases: {len(analysis['legal_cases'])}
- Key individuals: {len(analysis['key_individuals'])}

FINANCIAL EXPOSURE:
- Total (Crores): ₹{analysis['asset_summary'].get('total_crores', 0):.2f} crore
- Total (Lakhs): ₹{analysis['asset_summary'].get('total_lakhs', 0):.2f} lakh
- Largest amounts: {', '.join(analysis['asset_summary'].get('largest_amounts', [])[:5])}

TOP COMPANIES INVOLVED:
{self._format_companies(analysis['companies'][:10])}

PROPERTIES IDENTIFIED:
{self._format_properties(analysis['properties'][:10])}

BANK ACCOUNTS/FINANCIAL INSTRUMENTS:
{', '.join(analysis['bank_accounts'][:10]) if analysis['bank_accounts'] else 'None clearly identified'}

KEY INDIVIDUALS:
{', '.join(analysis['key_individuals'][:15]) if analysis['key_individuals'] else 'None clearly identified'}

LEGAL CASES:
{self._format_legal_cases(analysis['legal_cases'][:8])}

YOUR TASK:
Write a comprehensive asset tracing report that:
1. Summarizes the financial exposure clearly
2. Lists key assets by category (companies, properties, bank accounts)
3. Identifies the key players involved
4. Notes any patterns or red flags
5. Provides recommendations for further investigation
6. Maintains professional investigator tone
7. Cites sources where specific claims are made

Be thorough but concise. Use bullet points for clarity. Focus on actionable intelligence.
"""
        
        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an expert financial crime investigator specializing in asset tracing. Provide detailed, professional analysis."
                    },
                    {
                        "role": "user",
                        "content": context
                    }
                ],
                temperature=0.3,
                max_tokens=2000
            )
            
            return response.choices[0].message.content
            
        except Exception as e:
            logger.error(f"AI analysis error: {str(e)}")
            return self._generate_fallback_report(analysis, query)
    
    def _format_companies(self, companies: List[Dict]) -> str:
        """Format company list"""
        if not companies:
            return "No companies clearly identified"
        
        lines = []
        for comp in companies:
            lines.append(f"  • {comp['name']} (Source: {comp['source']})")
        return '\n'.join(lines)
    
    def _format_properties(self, properties: List[Dict]) -> str:
        """Format property list"""
        if not properties:
            return "No properties clearly identified"
        
        lines = []
        for prop in properties:
            lines.append(f"  • {prop['description']} (Source: {prop['source']})")
        return '\n'.join(lines)
    
    def _format_legal_cases(self, cases: List[Dict]) -> str:
        """Format legal cases"""
        if not cases:
            return "No legal cases clearly identified"
        
        lines = []
        for case in cases:
            lines.append(f"  • {case['case_id']} (Source: {case['source']})")
        return '\n'.join(lines)
    
    def _generate_fallback_report(self, analysis: Dict, query: str) -> str:
        """Fallback report if AI fails"""
        report = f"""
# Asset Tracing Report: {query}

## Financial Exposure
- **Total Amount (Crores)**: ₹{analysis['asset_summary'].get('total_crores', 0):.2f} crore
- **Total Amount (Lakhs)**: ₹{analysis['asset_summary'].get('total_lakhs', 0):.2f} lakh

## Assets Identified

### Companies ({len(analysis['companies'])})
"""
        for comp in analysis['companies'][:10]:
            report += f"- {comp['name']}\n"
        
        report += f"\n### Properties ({len(analysis['properties'])})\n"
        for prop in analysis['properties'][:10]:
            report += f"- {prop['description']}\n"
        
        report += f"\n### Bank Accounts ({len(analysis['bank_accounts'])})\n"
        for acc in analysis['bank_accounts'][:10]:
            report += f"- {acc}\n"
        
        report += f"\n### Key Individuals ({len(analysis['key_individuals'])})\n"
        for person in analysis['key_individuals'][:15]:
            report += f"- {person}\n"
        
        return report


# ============ STREAMLIT APP ============

def main():
    st.title("🔍 Advanced Asset Tracing AI")
    st.markdown("### *Deep Financial Investigation & Asset Discovery System*")
    
    # Get API keys
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    SERPAPI_KEY = os.getenv("SERPAPI_KEY")
    
    if not OPENAI_API_KEY or not SERPAPI_KEY:
        st.error("❌ API keys not found. Please set OPENAI_API_KEY and SERPAPI_KEY in .env file")
        return
    
    # Initialize
    if 'search_engine' not in st.session_state:
        st.session_state.search_engine = EnhancedSearchEngine(SERPAPI_KEY)
    
    if 'tracer' not in st.session_state:
        st.session_state.tracer = AssetTracingAI(OPENAI_API_KEY, st.session_state.search_engine)
    
    # Sidebar
    with st.sidebar:
        st.markdown("### 🎯 Investigation Focus")
        
        focus = st.selectbox(
            "Select Investigation Type:",
            ["comprehensive", "properties", "companies", "bank_accounts", "legal"],
            format_func=lambda x: x.replace('_', ' ').title()
        )
        
        st.markdown("---")
        st.markdown("### 📋 Quick Searches")
        
        quick_searches = [
            "Vijay Mallya assets",
            "Nirav Modi properties",
            "Lalit Modi companies",
            "Mehul Choksi bank accounts"
        ]
        
        for qs in quick_searches:
            if st.button(qs, use_container_width=True):
                st.session_state.quick_search = qs
                st.rerun()
        
        st.markdown("---")
        st.markdown("### ℹ️ About")
        st.info("This AI system performs deep asset tracing by scraping official records, court documents, news sources, and regulatory filings.")
    
    # Main interface
    st.markdown("### 🔎 Asset Search")
    
    col1, col2 = st.columns([4, 1])
    
    with col1:
        default_query = st.session_state.get('quick_search', '')
        if 'quick_search' in st.session_state:
            del st.session_state.quick_search
        
        query = st.text_input(
            "Enter person/company name:",
            value=default_query,
            placeholder="e.g., 'Vijay Mallya' or 'Kingfisher Airlines'",
            label_visibility="collapsed"
        )
    
    with col2:
        search_btn = st.button("🔍 Trace Assets", type="primary", use_container_width=True)
    
    # Process search
    if search_btn and query:
        result = st.session_state.tracer.trace_assets(query, focus)
        st.session_state.last_result = result
    
    # Display results
    if 'last_result' in st.session_state:
        result = st.session_state.last_result
        analysis = result['analysis']
        
        st.markdown("---")
        st.markdown("## 📊 Investigation Results")
        
        # Key metrics
        col1, col2, col3, col4 = st.columns(4)
        
        with col1:
            st.metric("Total Exposure (Cr)", f"₹{analysis['asset_summary'].get('total_crores', 0):.2f}")
        
        with col2:
            st.metric("Companies Found", len(analysis['companies']))
        
        with col3:
            st.metric("Properties", len(analysis['properties']))
        
        with col4:
            st.metric("Legal Cases", len(analysis['legal_cases']))
        
        # AI Report
        st.markdown("### 📝 Asset Tracing Report")
        st.markdown(result['report'])
        
        # Detailed breakdown
        tabs = st.tabs(["💼 Companies", "🏢 Properties", "🏦 Bank Accounts", "👥 Individuals", "⚖️ Legal Cases"])
        
        with tabs[0]:
            if analysis['companies']:
                st.markdown(f"**{len(analysis['companies'])} companies identified:**")
                for comp in analysis['companies']:
                    st.markdown(f"""
                    <div class="asset-card">
                        <strong>{comp['name']}</strong><br>
                        <span class="source-chip">{comp['source']}</span>
                        <a href="{comp['url']}" target="_blank">View Source</a>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No companies clearly identified in available sources")
        
        with tabs[1]:
            if analysis['properties']:
                st.markdown(f"**{len(analysis['properties'])} properties identified:**")
                for prop in analysis['properties']:
                    st.markdown(f"""
                    <div class="property-detail">
                        {prop['description']}<br>
                        <span class="source-chip">{prop['source']}</span>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No properties clearly identified in available sources")
        
        with tabs[2]:
            if analysis['bank_accounts']:
                st.markdown(f"**{len(analysis['bank_accounts'])} bank references found:**")
                for acc in analysis['bank_accounts']:
                    st.markdown(f'<div class="entity-badge">{acc}</div>', unsafe_allow_html=True)
            else:
                st.info("No bank account details found in available sources")
        
        with tabs[3]:
            if analysis['key_individuals']:
                st.markdown(f"**{len(analysis['key_individuals'])} individuals mentioned:**")
                cols = st.columns(3)
                for i, person in enumerate(analysis['key_individuals']):
                    with cols[i % 3]:
                        st.markdown(f'<div class="entity-badge">{person}</div>', unsafe_allow_html=True)
            else:
                st.info("No key individuals clearly identified")
        
        with tabs[4]:
            if analysis['legal_cases']:
                st.markdown(f"**{len(analysis['legal_cases'])} legal cases found:**")
                for case in analysis['legal_cases']:
                    st.markdown(f"""
                    <div class="money-trail">
                        <strong>Case:</strong> {case['case_id']}<br>
                        <span class="source-chip">{case['source']}</span>
                    </div>
                    """, unsafe_allow_html=True)
            else:
                st.info("No legal cases clearly identified")

if __name__ == "__main__":
    main()
