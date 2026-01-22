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
    page_title="Asset Tracing AI - Investigation Chat",
    page_icon="🔍",
    layout="wide",
    initial_sidebar_state="expanded"
)

# Chat-style styling
st.markdown("""
<style>
.main {
    background-color: #f5f5f5;
}
.stTextInput>div>div>input {
    background-color: white;
}
.chat-message {
    padding: 1.5rem;
    border-radius: 0.5rem;
    margin-bottom: 1rem;
    display: flex;
    flex-direction: column;
}
.chat-message.user {
    background-color: #e3f2fd;
    border-left: 5px solid #2196F3;
}
.chat-message.assistant {
    background-color: #ffffff;
    border-left: 5px solid #4CAF50;
    box-shadow: 0 1px 2px rgba(0,0,0,0.1);
}
.chat-message .message-content {
    color: #1a1a1a;
    line-height: 1.6;
    font-size: 1.05rem;
}
.chat-message .timestamp {
    color: #666;
    font-size: 0.75rem;
    margin-top: 0.5rem;
}
.follow-up-box {
    background: #fffbf0;
    border: 1px solid #ffd54f;
    border-radius: 8px;
    padding: 15px;
    margin-top: 15px;
}
.follow-up-box h4 {
    color: #f57c00;
    font-size: 0.9rem;
    margin-bottom: 10px;
    font-weight: 600;
}
.follow-up-item {
    color: #5d4037;
    padding: 8px 0;
    border-bottom: 1px solid #ffe082;
    font-size: 0.95rem;
}
.follow-up-item:last-child {
    border-bottom: none;
}
.evidence-section {
    background: #f8f9fa;
    border-radius: 8px;
    padding: 12px;
    margin-top: 12px;
    font-size: 0.9rem;
}
.evidence-badge {
    display: inline-block;
    background: #e3f2fd;
    color: #1976d2;
    padding: 4px 10px;
    border-radius: 12px;
    margin: 3px;
    font-size: 0.85rem;
}
.source-link {
    display: inline-block;
    color: #1976d2;
    text-decoration: none;
    font-size: 0.85rem;
    margin: 3px;
    padding: 2px 8px;
    border-radius: 4px;
    background: #e3f2fd;
}
.source-link:hover {
    background: #bbdefb;
}
.chat-input-container {
    position: sticky;
    bottom: 0;
    background: white;
    padding: 1rem;
    border-top: 2px solid #e0e0e0;
    box-shadow: 0 -2px 10px rgba(0,0,0,0.05);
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

            if response.encoding is None or response.encoding == 'ISO-8859-1':
                response.encoding = 'utf-8'

            soup = BeautifulSoup(response.content, 'html.parser', from_encoding='utf-8')

            for tag in soup(['script', 'style', 'nav', 'footer', 'header', 'aside', 'iframe']):
                tag.decompose()

            content = self._extract_relevant_content(soup, context)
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
        if soup.title and soup.title.string:
            return soup.title.string.strip()
        h1 = soup.find('h1')
        if h1:
            return h1.get_text().strip()
        return "Document"

    def _extract_relevant_content(self, soup, context: str) -> str:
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

        text = main_content.get_text(separator=' ', strip=True)
        text = re.sub(r'\s+', ' ', text)

        return text[:15000]

    def _extract_structured_asset_data(self, soup, html_text: str) -> Dict:
        data = {
            'amounts': [],
            'companies': [],
            'properties': [],
            'bank_accounts': [],
            'directors': [],
            'case_numbers': [],
        }

        text = soup.get_text()

        amount_patterns = [
            r'₹\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|crores|lakh|lakhs|million|billion|cr|lk|L|Cr))?',
            r'Rs\.?\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|crores|lakh|lakhs|million|billion|cr|lk))?',
            r'INR\s*[\d,]+(?:\.\d+)?(?:\s*(?:crore|crores|lakh|lakhs|million|billion))?',
            r'USD\s*[\d,]+(?:\.\d+)?(?:\s*(?:million|billion))?',
            r'\$\s*[\d,]+(?:\.\d+)?(?:\s*(?:million|billion))?'
        ]

        for pattern in amount_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['amounts'].extend(matches)

        company_patterns = [
            r'\b[A-Z][A-Za-z\s&]+(?:Pvt\.?\s*Ltd\.?|Limited|Ltd\.?|Private Limited|Pvt\s*Ltd|Inc\.?|Corporation|Corp\.?|LLP)\b',
        ]

        for pattern in company_patterns:
            matches = re.findall(pattern, text)
            data['companies'].extend(matches)

        name_patterns = [
            r'\b(?:Mr\.?|Mrs\.?|Ms\.?|Shri|Smt\.?|Dr\.?)\s+[A-Z][a-z]+(?:\s+[A-Z][a-z]+){1,3}\b',
        ]

        for pattern in name_patterns:
            matches = re.findall(pattern, text)
            data['directors'].extend(matches)

        property_patterns = [
            r'(?:Plot|Flat|House|Apartment|Villa|Office)\s+(?:No\.?|Number)?\s*[A-Z0-9/-]+',
        ]

        for pattern in property_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['properties'].extend(matches)

        bank_patterns = [
            r'\b(?:State Bank of India|SBI|HDFC Bank|ICICI Bank|Axis Bank|PNB|Bank of Baroda)\b'
        ]

        for pattern in bank_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['bank_accounts'].extend(matches)

        case_patterns = [
            r'(?:FIR|RC|ECIR|CC|Case)\s+(?:No\.?|Number)?\s*[\dA-Z/-]+',
        ]

        for pattern in case_patterns:
            matches = re.findall(pattern, text, re.IGNORECASE)
            data['case_numbers'].extend(matches)

        for key in data:
            if isinstance(data[key], list):
                seen = set()
                unique = []
                for item in data[key]:
                    item_clean = item.strip()
                    if item_clean and item_clean not in seen:
                        seen.add(item_clean)
                        unique.append(item_clean)
                data[key] = unique[:30]

        return data

    def _identify_source_type(self, url: str) -> str:
        domain = urlparse(url).netloc.lower()

        if 'mca.gov.in' in domain:
            return 'Corporate Registry'
        elif 'indiankanoon.org' in domain or 'sci.gov.in' in domain or 'nclt' in domain:
            return 'Legal/Court'
        elif 'sebi.gov.in' in domain or 'rbi.org.in' in domain:
            return 'Regulatory'
        elif 'enforcementdirectorate.gov.in' in domain:
            return 'Investigation Agency'
        elif any(news in domain for news in ['economictimes', 'livemint', 'moneycontrol', 'business-standard', 'thehindu']):
            return 'Financial News'
        else:
            return 'General'


class EnhancedSearchEngine:
    """Advanced search with SERPAPI"""

    def __init__(self, api_key: str):
        self.api_key = api_key or os.getenv("SERPAPI_KEY")
        self.base_url = "https://serpapi.com/search"
        self.scraper = IndianAssetTracer()

    def deep_asset_search(self, query: str, focus: str = "comprehensive") -> Dict:
        results = {
            'search_results': [],
            'scraped_content': [],
            'query': query,
            'focus': focus,
            'timestamp': datetime.now().isoformat()
        }

        search_queries = self._generate_asset_queries(query, focus)

        for sq in search_queries[:5]:
            search_results = self._execute_search(sq)
            results['search_results'].extend(search_results)
            time.sleep(1)

        urls_to_scrape = self._prioritize_urls(results['search_results'])

        if urls_to_scrape:
            scraped = self._scrape_concurrently(urls_to_scrape, query)
            results['scraped_content'] = scraped

        return results

    def _generate_asset_queries(self, query: str, focus: str) -> List[str]:
        queries = [
            query,
            f'{query} assets',
            f'{query} properties',
            f'{query} companies',
            f'{query} investigation',
            f'{query} site:indiankanoon.org',
            f'{query} site:sebi.gov.in'
        ]
        return queries

    def _execute_search(self, query: str) -> List[Dict]:
        if not self.api_key:
            return []

        try:
            params = {
                'q': query,
                'api_key': self.api_key,
                'num': 10,
                'engine': 'google',
                'hl': 'en',
                'gl': 'in'
            }

            response = requests.get(self.base_url, params=params, timeout=15)

            if response.status_code == 200:
                data = response.json()
                return self._parse_search_results(data)

        except Exception as e:
            logger.error(f"Search error: {str(e)}")

        return []

    def _parse_search_results(self, data: Dict) -> List[Dict]:
        results = []

        for item in data.get('organic_results', []):
            if item.get('link'):
                results.append({
                    'title': item.get('title', ''),
                    'link': item.get('link'),
                    'snippet': item.get('snippet', ''),
                    'source': urlparse(item['link']).netloc
                })

        return results

    def _prioritize_urls(self, results: List[Dict]) -> List[str]:
        priority_domains = [
            'indiankanoon.org',
            'sebi.gov.in',
            'enforcementdirectorate.gov.in',
            'economictimes.indiatimes.com',
            'livemint.com'
        ]

        prioritized = []
        seen = set()

        for result in results:
            url = result['link']
            if url in seen:
                continue
            for domain in priority_domains:
                if domain in url:
                    prioritized.append(url)
                    seen.add(url)
                    break

        for result in results:
            url = result['link']
            if url not in seen and len(prioritized) < 15:
                prioritized.append(url)
                seen.add(url)

        return prioritized[:10]

    def _scrape_concurrently(self, urls: List[str], context: str) -> List[Dict]:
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


class ConversationalInvestigator:
    """Conversational AI investigator with memory"""

    def __init__(self, openai_key: str, search_engine: EnhancedSearchEngine):
        self.client = openai.OpenAI(api_key=openai_key or os.getenv("OPENAI_API_KEY"))
        self.search_engine = search_engine
        self.model = "gpt-4-turbo-preview"
        self.conversation_history = []

    def investigate(self, query: str) -> Dict:
        """Main investigation function"""

        # Search for evidence
        search_data = self.search_engine.deep_asset_search(query)

        # Extract evidence
        evidence = self._extract_evidence(search_data)

        # Generate response
        response = self._generate_conversational_response(query, evidence)

        # Store in conversation history
        conversation_entry = {
            'timestamp': datetime.now().strftime("%I:%M %p"),
            'query': query,
            'response': response['narrative'],
            'follow_ups': response['follow_ups'],
            'evidence': evidence,
            'role': 'assistant'
        }

        self.conversation_history.append({
            'timestamp': datetime.now().strftime("%I:%M %p"),
            'query': query,
            'role': 'user'
        })

        self.conversation_history.append(conversation_entry)

        return conversation_entry

    def _extract_evidence(self, search_data: Dict) -> Dict:
        evidence = {
            'people': set(),
            'companies': set(),
            'amounts': set(),
            'properties': set(),
            'legal_cases': set(),
            'sources': []
        }

        for content in search_data.get('scraped_content', []):
            structured = content.get('structured_data', {})

            if structured.get('directors'):
                evidence['people'].update(structured['directors'][:10])

            if structured.get('companies'):
                evidence['companies'].update([c for c in structured['companies'][:10] if len(c) > 5])

            if structured.get('amounts'):
                evidence['amounts'].update(structured['amounts'][:15])

            if structured.get('properties'):
                evidence['properties'].update([p for p in structured['properties'][:8] if len(p) > 5])

            if structured.get('case_numbers'):
                evidence['legal_cases'].update(structured['case_numbers'][:5])

            evidence['sources'].append({
                'title': content.get('title', 'Unknown'),
                'url': content.get('url', ''),
                'type': content.get('source_type', 'General')
            })

        evidence['people'] = list(evidence['people'])[:12]
        evidence['companies'] = list(evidence['companies'])[:12]
        evidence['amounts'] = list(evidence['amounts'])[:15]
        evidence['properties'] = list(evidence['properties'])[:8]
        evidence['legal_cases'] = list(evidence['legal_cases'])[:8]

        return evidence

    def _generate_conversational_response(self, query: str, evidence: Dict) -> Dict:

        # Build context from previous conversations
        history_context = ""
        if len(self.conversation_history) > 0:
            history_context = "\n\nPREVIOUS CONVERSATION:\n"
            for conv in self.conversation_history[-4:]:
                if conv['role'] == 'user':
                    history_context += f"Partner: {conv['query']}\n"
                else:
                    history_context += f"You: {conv['response'][:150]}...\n"

        evidence_text = f"""
EVIDENCE COLLECTED:

People: {', '.join(evidence['people'][:8]) if evidence['people'] else 'None identified'}
Companies: {', '.join(evidence['companies'][:8]) if evidence['companies'] else 'None found'}
Amounts: {', '.join(evidence['amounts'][:8]) if evidence['amounts'] else 'No amounts'}
Properties: {', '.join(evidence['properties'][:5]) if evidence['properties'] else 'None'}
Legal Cases: {', '.join(evidence['legal_cases'][:5]) if evidence['legal_cases'] else 'None'}
Sources: {len(evidence['sources'])} documents analyzed
"""

        prompt = f"""You are a financial crimes investigator having a conversation with your investigation partner.

{history_context}

Current Question: {query}

{evidence_text}

Respond naturally like you're briefing your partner. Be conversational:
- Start with what stands out
- Mention key people and their roles
- Note any red flags or patterns
- Share your investigative instincts
- Point out what needs more digging

Keep it under 250 words. Sound human and direct. No bullet points or formal structure."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {
                        "role": "system",
                        "content": "You are an experienced financial investigator. Speak naturally and conversationally."
                    },
                    {
                        "role": "user",
                        "content": prompt
                    }
                ],
                temperature=0.7,
                max_tokens=600
            )

            narrative = response.choices[0].message.content
            follow_ups = self._generate_followup_questions(query, evidence)

            return {
                'narrative': narrative,
                'follow_ups': follow_ups
            }

        except Exception as e:
            logger.error(f"AI error: {str(e)}")
            return {
                'narrative': f"I've found some information about {query}. Let me analyze the evidence we have and get back to you with more details.",
                'follow_ups': self._generate_followup_questions(query, evidence)
            }

    def _generate_followup_questions(self, query: str, evidence: Dict) -> List[str]:
        follow_ups = []

        if evidence['people']:
            follow_ups.append(f"What are {evidence['people'][0]}'s business connections?")
            if len(evidence['people']) > 1:
                follow_ups.append(f"How are {evidence['people'][0]} and {evidence['people'][1]} connected?")

        if evidence['companies']:
            follow_ups.append(f"Who owns and controls {evidence['companies'][0]}?")

        follow_ups.extend([
            f"Any offshore accounts linked to {query.split()[0]}?",
            f"What transactions happened in the last year?",
            f"Are there family members involved?"
        ])

        return follow_ups[:4]

    def clear_memory(self):
        self.conversation_history = []


# ============ STREAMLIT APP ============

def main():
    st.title("🔍 Asset Tracing Investigation")
    st.markdown("*Your AI Investigation Partner*")

    # Get API keys
    OPENAI_API_KEY = os.getenv("OPENAI_API_KEY")
    SERPAPI_KEY = os.getenv("SERPAPI_KEY")

    if not OPENAI_API_KEY or not SERPAPI_KEY:
        st.error("❌ API keys not found. Set OPENAI_API_KEY and SERPAPI_KEY in .env file")
        return

    # Initialize
    if 'search_engine' not in st.session_state:
        st.session_state.search_engine = EnhancedSearchEngine(SERPAPI_KEY)

    if 'investigator' not in st.session_state:
        st.session_state.investigator = ConversationalInvestigator(OPENAI_API_KEY, st.session_state.search_engine)

    if 'processing' not in st.session_state:
        st.session_state.processing = False

    # Sidebar
    with st.sidebar:
        st.markdown("### 💬 Investigation History")

        if st.session_state.investigator.conversation_history:
            user_queries = [conv for conv in st.session_state.investigator.conversation_history if conv['role'] == 'user']
            st.markdown(f"**{len(user_queries)} questions asked**")

            if st.button("🗑️ Clear History", use_container_width=True):
                st.session_state.investigator.clear_memory()
                st.rerun()
        else:
            st.info("No history yet. Start investigating!")

        st.markdown("---")
        st.markdown("### ℹ️ About")
        st.markdown("""
        This AI investigator searches through:
        - Court documents
        - Regulatory filings  
        - News reports
        - Corporate registries

        Ask naturally like you would with a partner.
        """)

    # Display chat history
    chat_container = st.container()

    with chat_container:
        if st.session_state.investigator.conversation_history:
            for message in st.session_state.investigator.conversation_history:
                if message['role'] == 'user':
                    st.markdown(f"""
                    <div class="chat-message user">
                        <div class="message-content"><strong>You:</strong> {message['query']}</div>
                        <div class="timestamp">{message['timestamp']}</div>
                    </div>
                    """, unsafe_allow_html=True)
                else:
                    st.markdown(f"""
                    <div class="chat-message assistant">
                        <div class="message-content">{message['response']}</div>
                        <div class="timestamp">{message['timestamp']}</div>
                    </div>
                    """, unsafe_allow_html=True)

                    # Follow-up suggestions (non-clickable)
                    if message.get('follow_ups'):
                        follow_up_html = '<div class="follow-up-box"><h4>💡 Consider asking:</h4>'
                        for i, question in enumerate(message['follow_ups'], 1):
                            follow_up_html += f'<div class="follow-up-item">{i}. {question}</div>'
                        follow_up_html += '</div>'
                        st.markdown(follow_up_html, unsafe_allow_html=True)

                    # Evidence section (collapsible)
                    with st.expander("📁 View Evidence", expanded=False):
                        col1, col2 = st.columns(2)

                        with col1:
                            if message['evidence']['people']:
                                st.markdown("**👥 People:**")
                                for person in message['evidence']['people'][:8]:
                                    st.markdown(f"- {person}")

                            if message['evidence']['companies']:
                                st.markdown("**🏢 Companies:**")
                                for company in message['evidence']['companies'][:8]:
                                    st.markdown(f"- {company}")

                        with col2:
                            if message['evidence']['amounts']:
                                st.markdown("**💰 Amounts:**")
                                for amount in message['evidence']['amounts'][:8]:
                                    st.markdown(f"- {amount}")

                            if message['evidence']['legal_cases']:
                                st.markdown("**⚖️ Cases:**")
                                for case in message['evidence']['legal_cases']:
                                    st.markdown(f"- {case}")

                        if message['evidence']['sources']:
                            st.markdown("**🔗 Sources:**")
                            for source in message['evidence']['sources'][:5]:
                                st.markdown(f"[{source['type']}] [{source['title'][:60]}...]({source['url']})")
        else:
            st.markdown("""
            <div style="text-align: center; padding: 3rem; color: #666;">
                <h3>👋 Ready to investigate?</h3>
                <p>Ask me anything about financial investigations, asset tracing, or suspicious activities.</p>
                <p style="font-size: 0.9rem; margin-top: 1rem;">Examples:<br>
                "Who is Vijay Mallya and what assets does he have?"<br>
                "Tell me about Nirav Modi's companies"<br>
                "What properties are linked to Lalit Modi?"</p>
            </div>
            """, unsafe_allow_html=True)

    # Chat input at bottom
    st.markdown("---")

    query = st.chat_input("Ask about any investigation...", key="chat_input")

    if query and not st.session_state.processing:
        st.session_state.processing = True

        with st.spinner("🔍 Investigating..."):
            try:
                result = st.session_state.investigator.investigate(query)
            except Exception as e:
                st.error(f"Investigation error: {str(e)}")
            finally:
                st.session_state.processing = False

        st.rerun()

if __name__ == "__main__":
    main()