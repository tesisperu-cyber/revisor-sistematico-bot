"""
RevisorSistematicoBot - Módulo principal
Búsqueda multi-fuente (10 bases) + Generación APA 7
"""

import requests
import time
import json
import re
import xml.etree.ElementTree as ET
from typing import Optional, Dict, List
from datetime import datetime

from docx import Document
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.shared import Pt, Inches


# ============================================================
# CLIENTE LLM (Groq)
# ============================================================

class LLMClient:
    """Cliente unificado para LLM via Groq"""

    def __init__(self, api_key: str, model: str = "llama-3.3-70b-versatile"):
        from groq import Groq
        self.client = Groq(api_key=api_key)
        self.model = model
        self.timeout = 120

    def generate(self, prompt: str, system: Optional[str] = None,
                 temperature: float = 0.7, max_tokens: int = 1024) -> str:
        try:
            messages = []
            if system:
                messages.append({"role": "system", "content": system})
            messages.append({"role": "user", "content": prompt})

            response = self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                temperature=temperature,
                max_tokens=max_tokens,
                timeout=self.timeout
            )
            return response.choices[0].message.content
        except Exception as e:
            return f"[Error generando contenido: {e}]"


# ============================================================
# AGENTE DE BÚSQUEDA MULTI-FUENTE
# ============================================================

class MultiSourceSearchAgent:
    """Agente de búsqueda en 10 bases académicas Open Source"""

    def __init__(self):
        self.apis = {
            'crossref': 'https://api.crossref.org/works',
            'semantic': 'https://api.semanticscholar.org/graph/v1/paper/search',
            'openalex': 'https://api.openalex.org/works',
            'core': 'https://api.core.ac.uk/v3/search/works',
            'europepmc': 'https://www.ebi.ac.uk/europepmc/webservices/rest/search',
            'doaj': 'https://doaj.org/api/search/articles',
            'arxiv': 'http://export.arxiv.org/api/query',
            'pubmed': 'https://eutils.ncbi.nlm.nih.gov/entrez/eutils'
        }

    def _detect_publication_type(self, item: Dict, source: str) -> str:
        item_type = str(item.get('type', '')).lower()
        if 'dissertation' in item_type or 'thesis' in item_type:
            return 'thesis'
        if 'book' in item_type and 'chapter' not in item_type:
            return 'book'
        if 'chapter' in item_type:
            return 'book_chapter'
        if 'proceedings' in item_type or 'conference' in item_type:
            return 'conference'
        if source == 'arxiv':
            return 'preprint'
        return 'journal'

    def _parse_authors(self, authors_data, source: str) -> List[Dict]:
        authors = []
        if not authors_data:
            return authors

        for a in authors_data[:6]:
            family = ''
            given = ''

            if source in ['crossref', 'doaj']:
                family = a.get('family', '') or a.get('lastname', '')
                given = a.get('given', '') or a.get('firstname', '')
            elif source == 'openalex':
                name = a.get('author', {}).get('display_name', '') or a.get('display_name', '')
                parts = name.rsplit(' ', 1) if name else ['', '']
                given = parts[0] if len(parts) > 1 else ''
                family = parts[-1] if parts else ''
            elif source == 'google_scholar':
                name = a.get('name', '') if isinstance(a, dict) else str(a)
                parts = name.rsplit(' ', 1) if name else ['', '']
                given = parts[0] if len(parts) > 1 else ''
                family = parts[-1] if parts else ''
            elif source == 'pubmed':
                if isinstance(a, dict):
                    family = a.get('LastName', a.get('family', ''))
                    given = a.get('ForeName', a.get('given', ''))
                elif isinstance(a, str):
                    parts = a.rsplit(' ', 1)
                    given = parts[0] if len(parts) > 1 else ''
                    family = parts[-1] if parts else ''
            elif source in ['semantic', 'core', 'europepmc', 'arxiv']:
                name = a.get('name', '') or a.get('fullName', '') or str(a)
                if isinstance(name, dict):
                    name = name.get('name', '')
                parts = name.rsplit(' ', 1) if name else ['', '']
                given = parts[0] if len(parts) > 1 else ''
                family = parts[-1] if parts else ''
            else:
                family = str(a.get('family', a.get('name', '')))
                given = str(a.get('given', ''))

            if family:
                initial = given[0] + '.' if given else ''
                authors.append({
                    'family': family,
                    'given': given,
                    'initial': initial,
                    'full': f"{family}, {initial}" if initial else family
                })

        return authors

    def search_google_scholar(self, topic: str, max_results: int = 20) -> List[Dict]:
        results = []
        try:
            from scholarly import scholarly
            search_query = scholarly.search_pubs(topic)
            count = 0
            for paper in search_query:
                if count >= max_results:
                    break
                bib = paper.get('bib', {})
                title = bib.get('title', '')
                if not title:
                    continue
                authors_raw = bib.get('author', '')
                authors_list = []
                if isinstance(authors_raw, str):
                    authors_list = [{'name': a.strip()} for a in authors_raw.split(' and ')]
                elif isinstance(authors_raw, list):
                    authors_list = [{'name': a} if isinstance(a, str) else a for a in authors_raw]
                year = bib.get('pub_year', bib.get('year', None))
                results.append({
                    'title': title,
                    'authors': self._parse_authors(authors_list, 'google_scholar'),
                    'year': int(year) if year else None,
                    'doi': '',
                    'journal': bib.get('venue', bib.get('journal', '')),
                    'abstract': bib.get('abstract', '')[:300] if bib.get('abstract') else '',
                    'type': 'journal',
                    'source': 'Google Scholar',
                    'language': 'multi',
                    'citations': paper.get('num_citations', 0)
                })
                count += 1
                time.sleep(0.3)
        except Exception:
            pass
        return results

    def search_pubmed(self, topic: str, max_results: int = 20) -> List[Dict]:
        results = []
        try:
            search_response = requests.get(
                f"{self.apis['pubmed']}/esearch.fcgi",
                params={'db': 'pubmed', 'term': topic, 'retmax': max_results,
                        'retmode': 'json', 'sort': 'relevance'},
                timeout=30
            )
            if search_response.status_code != 200:
                return results
            id_list = search_response.json().get('esearchresult', {}).get('idlist', [])
            if not id_list:
                return results

            fetch_response = requests.get(
                f"{self.apis['pubmed']}/efetch.fcgi",
                params={'db': 'pubmed', 'id': ','.join(id_list),
                        'rettype': 'xml', 'retmode': 'xml'},
                timeout=30
            )
            if fetch_response.status_code == 200:
                root = ET.fromstring(fetch_response.content)
                for article in root.findall('.//PubmedArticle'):
                    medline = article.find('.//MedlineCitation')
                    if medline is None:
                        continue
                    art = medline.find('.//Article')
                    if art is None:
                        continue
                    title_elem = art.find('.//ArticleTitle')
                    title = ''.join(title_elem.itertext()).strip() if title_elem is not None else ''
                    if not title:
                        continue
                    authors_list = []
                    for author in art.findall('.//Author'):
                        lastname = author.find('LastName')
                        forename = author.find('ForeName')
                        if lastname is not None:
                            authors_list.append({
                                'LastName': lastname.text or '',
                                'ForeName': forename.text if forename is not None else ''
                            })
                    year = None
                    pub_date = art.find('.//Journal/JournalIssue/PubDate')
                    if pub_date is not None:
                        year_elem = pub_date.find('Year')
                        if year_elem is not None:
                            year = int(year_elem.text)
                    doi = ''
                    for eid in article.findall('.//ArticleId'):
                        if eid.get('IdType') == 'doi':
                            doi = eid.text or ''
                            break
                    journal = ''
                    journal_elem = art.find('.//Journal/Title')
                    if journal_elem is not None:
                        journal = journal_elem.text or ''
                    volume, issue, pages = '', '', ''
                    ji = art.find('.//Journal/JournalIssue')
                    if ji is not None:
                        vol_elem = ji.find('Volume')
                        iss_elem = ji.find('Issue')
                        volume = vol_elem.text if vol_elem is not None else ''
                        issue = iss_elem.text if iss_elem is not None else ''
                    pag_elem = art.find('.//Pagination/MedlinePgn')
                    if pag_elem is not None:
                        pages = pag_elem.text or ''
                    pmid = ''
                    pmid_elem = medline.find('PMID')
                    if pmid_elem is not None:
                        pmid = pmid_elem.text or ''
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(authors_list, 'pubmed'),
                        'year': year,
                        'doi': doi,
                        'pmid': pmid,
                        'journal': journal,
                        'volume': volume,
                        'issue': issue,
                        'pages': pages,
                        'type': 'journal',
                        'source': 'PubMed',
                        'language': 'en'
                    })
        except Exception:
            pass
        return results

    def search_crossref(self, topic: str, max_results: int = 30) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['crossref'],
                params={'query': topic, 'rows': max_results, 'sort': 'relevance'},
                timeout=30,
                headers={'User-Agent': 'RevisorSistematicoBot/1.0'}
            )
            if response.status_code == 200:
                items = response.json().get('message', {}).get('items', [])
                for item in items:
                    title = item.get('title', [''])[0] if item.get('title') else ''
                    if not title:
                        continue
                    year = None
                    for date_field in ['published-print', 'published-online', 'created']:
                        if item.get(date_field):
                            year = item[date_field].get('date-parts', [[None]])[0][0]
                            if year:
                                break
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(item.get('author', []), 'crossref'),
                        'year': year,
                        'doi': item.get('DOI', ''),
                        'journal': item.get('container-title', [''])[0] if item.get('container-title') else '',
                        'volume': item.get('volume', ''),
                        'issue': item.get('issue', ''),
                        'pages': item.get('page', ''),
                        'publisher': item.get('publisher', ''),
                        'type': self._detect_publication_type(item, 'crossref'),
                        'source': 'CrossRef',
                        'language': item.get('language', 'en')
                    })
        except Exception:
            pass
        return results

    def search_semantic_scholar(self, topic: str, max_results: int = 30) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['semantic'],
                params={'query': topic, 'limit': max_results,
                        'fields': 'title,authors,year,abstract,venue,publicationTypes,externalIds'},
                timeout=30
            )
            if response.status_code == 200:
                papers = response.json().get('data', [])
                for paper in papers:
                    title = paper.get('title', '')
                    if not title:
                        continue
                    doi = ''
                    ext_ids = paper.get('externalIds', {})
                    if ext_ids:
                        doi = ext_ids.get('DOI', '')
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(paper.get('authors', []), 'semantic'),
                        'year': paper.get('year'),
                        'doi': doi,
                        'journal': paper.get('venue', ''),
                        'abstract': paper.get('abstract', '')[:300] if paper.get('abstract') else '',
                        'type': 'journal',
                        'source': 'Semantic Scholar',
                        'language': 'en'
                    })
        except Exception:
            pass
        return results

    def search_openalex(self, topic: str, max_results: int = 30) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['openalex'],
                params={'search': topic, 'per_page': max_results, 'sort': 'relevance_score:desc'},
                timeout=30,
                headers={'User-Agent': 'RevisorSistematicoBot/1.0'}
            )
            if response.status_code == 200:
                works = response.json().get('results', [])
                for work in works:
                    title = work.get('title', '')
                    if not title:
                        continue
                    doi = work.get('doi', '').replace('https://doi.org/', '') if work.get('doi') else ''
                    journal = ''
                    if work.get('primary_location', {}).get('source'):
                        journal = work['primary_location']['source'].get('display_name', '')
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(work.get('authorships', []), 'openalex'),
                        'year': work.get('publication_year'),
                        'doi': doi,
                        'journal': journal,
                        'type': self._detect_publication_type(work, 'openalex'),
                        'source': 'OpenAlex',
                        'language': work.get('language', 'en')
                    })
        except Exception:
            pass
        return results

    def search_core(self, topic: str, max_results: int = 20) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['core'],
                params={'q': topic, 'limit': max_results},
                timeout=30,
                headers={'User-Agent': 'RevisorSistematicoBot/1.0'}
            )
            if response.status_code == 200:
                works = response.json().get('results', [])
                for work in works:
                    title = work.get('title', '')
                    if not title:
                        continue
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(work.get('authors', []), 'core'),
                        'year': work.get('yearPublished'),
                        'doi': work.get('doi', ''),
                        'journal': work.get('publisher', ''),
                        'type': 'journal',
                        'source': 'CORE',
                        'language': work.get('language', {}).get('code', 'en') if isinstance(work.get('language'), dict) else 'en'
                    })
        except Exception:
            pass
        return results

    def search_europe_pmc(self, topic: str, max_results: int = 20) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['europepmc'],
                params={'query': topic, 'format': 'json', 'pageSize': max_results, 'resultType': 'core'},
                timeout=30
            )
            if response.status_code == 200:
                articles = response.json().get('resultList', {}).get('result', [])
                for article in articles:
                    title = article.get('title', '')
                    if not title:
                        continue
                    authors_str = article.get('authorString', '')
                    authors = []
                    if authors_str:
                        for name in authors_str.split(', ')[:6]:
                            parts = name.rsplit(' ', 1)
                            family = parts[-1] if parts else ''
                            given = parts[0] if len(parts) > 1 else ''
                            initial = given[0] + '.' if given else ''
                            authors.append({'family': family, 'given': given, 'initial': initial,
                                            'full': f"{family}, {initial}" if initial else family})
                    year = article.get('pubYear')
                    results.append({
                        'title': title,
                        'authors': authors,
                        'year': int(year) if year else None,
                        'doi': article.get('doi', ''),
                        'journal': article.get('journalTitle', ''),
                        'volume': article.get('journalVolume', ''),
                        'issue': article.get('issue', ''),
                        'pages': article.get('pageInfo', ''),
                        'type': 'journal',
                        'source': 'Europe PMC',
                        'language': 'en'
                    })
        except Exception:
            pass
        return results

    def search_doaj(self, topic: str, max_results: int = 20) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['doaj'],
                params={'query': topic, 'pageSize': max_results},
                timeout=30
            )
            if response.status_code == 200:
                articles = response.json().get('results', [])
                for article in articles:
                    bibjson = article.get('bibjson', {})
                    title = bibjson.get('title', '')
                    if not title:
                        continue
                    doi = ''
                    for identifier in bibjson.get('identifier', []):
                        if identifier.get('type') == 'doi':
                            doi = identifier.get('id', '')
                            break
                    year = bibjson.get('year')
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(bibjson.get('author', []), 'doaj'),
                        'year': int(year) if year else None,
                        'doi': doi,
                        'journal': bibjson.get('journal', {}).get('title', ''),
                        'volume': bibjson.get('journal', {}).get('volume', ''),
                        'issue': bibjson.get('journal', {}).get('number', ''),
                        'pages': bibjson.get('start_page', ''),
                        'type': 'journal',
                        'source': 'DOAJ',
                        'language': bibjson.get('journal', {}).get('language', ['en'])[0] if bibjson.get('journal', {}).get('language') else 'en'
                    })
        except Exception:
            pass
        return results

    def search_arxiv(self, topic: str, max_results: int = 15) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                self.apis['arxiv'],
                params={'search_query': f'all:{topic}', 'start': 0,
                        'max_results': max_results, 'sortBy': 'relevance'},
                timeout=30
            )
            if response.status_code == 200:
                root = ET.fromstring(response.content)
                ns = {'atom': 'http://www.w3.org/2005/Atom'}
                for entry in root.findall('atom:entry', ns):
                    title = entry.find('atom:title', ns)
                    title = title.text.strip().replace('\n', ' ') if title is not None else ''
                    if not title:
                        continue
                    authors = []
                    for author in entry.findall('atom:author', ns)[:6]:
                        name = author.find('atom:name', ns)
                        if name is not None:
                            parts = name.text.rsplit(' ', 1)
                            given = parts[0] if len(parts) > 1 else ''
                            family = parts[-1]
                            initial = given[0] + '.' if given else ''
                            authors.append({'family': family, 'given': given, 'initial': initial,
                                            'full': f"{family}, {initial}" if initial else family})
                    published = entry.find('atom:published', ns)
                    year = int(published.text[:4]) if published is not None else None
                    arxiv_id = entry.find('atom:id', ns)
                    arxiv_id = arxiv_id.text.split('/abs/')[-1] if arxiv_id is not None else ''
                    results.append({
                        'title': title,
                        'authors': authors,
                        'year': year,
                        'doi': '',
                        'arxiv_id': arxiv_id,
                        'journal': 'arXiv',
                        'type': 'preprint',
                        'source': 'arXiv',
                        'language': 'en'
                    })
        except Exception:
            pass
        return results

    def search_scielo(self, topic: str, max_results: int = 20) -> List[Dict]:
        results = []
        try:
            response = requests.get(
                'https://api.crossref.org/works',
                params={'query': topic, 'rows': max_results, 'filter': 'publisher-name:scielo'},
                timeout=30,
                headers={'User-Agent': 'RevisorSistematicoBot/1.0'}
            )
            if response.status_code == 200:
                items = response.json().get('message', {}).get('items', [])
                for item in items:
                    title = item.get('title', [''])[0] if item.get('title') else ''
                    if not title:
                        continue
                    year = None
                    for date_field in ['published-print', 'published-online', 'created']:
                        if item.get(date_field):
                            year = item[date_field].get('date-parts', [[None]])[0][0]
                            if year:
                                break
                    results.append({
                        'title': title,
                        'authors': self._parse_authors(item.get('author', []), 'crossref'),
                        'year': year,
                        'doi': item.get('DOI', ''),
                        'journal': item.get('container-title', [''])[0] if item.get('container-title') else '',
                        'volume': item.get('volume', ''),
                        'issue': item.get('issue', ''),
                        'pages': item.get('page', ''),
                        'type': 'journal',
                        'source': 'SciELO',
                        'language': item.get('language', 'es')
                    })
        except Exception:
            pass
        return results

    @staticmethod
    def translate_topic(topic: str, llm_client) -> Dict[str, str]:
        """Traduce el tema ES → EN y PT usando el LLM. Retorna dict {es, en, pt}."""
        prompt = f"""Traduce el siguiente tema de investigación académica al inglés y al portugués.
Tema original (español): "{topic}"

Responde ÚNICAMENTE en este formato JSON exacto sin explicaciones ni markdown:
{{"es": "{topic}", "en": "traduccion al ingles aqui", "pt": "traducao ao portugues aqui"}}"""
        try:
            raw = llm_client.generate(prompt=prompt, temperature=0.1, max_tokens=200)
            raw = raw.strip().replace("```json", "").replace("```", "").strip()
            # Extraer JSON del texto si hay texto extra
            import re as _re
            match = _re.search(r'\{.*\}', raw, _re.DOTALL)
            if match:
                raw = match.group()
            data = json.loads(raw)
            return {
                'es': str(data.get('es', topic)),
                'en': str(data.get('en', topic)),
                'pt': str(data.get('pt', topic)),
            }
        except Exception:
            return {'es': topic, 'en': topic, 'pt': topic}

    def search_all(self, topic: str, max_per_source: int = 25,
                   progress_callback=None, topics_by_lang: Dict = None) -> Dict:
        """Búsqueda trilingüe (ES + EN + PT) en 10 bases de datos."""
        if topics_by_lang is None:
            topics_by_lang = {'es': topic, 'en': topic, 'pt': topic}

        topic_es = topics_by_lang.get('es', topic)
        topic_en = topics_by_lang.get('en', topic)
        topic_pt = topics_by_lang.get('pt', topic)

        all_results = []
        sources_count = {}

        search_plan = [
            ('Google Scholar 🇪🇸', self.search_google_scholar, topic_es, max_per_source // 2),
            ('Google Scholar 🇬🇧', self.search_google_scholar, topic_en, max_per_source // 2),
            ('Google Scholar 🇧🇷', self.search_google_scholar, topic_pt, max_per_source // 2),
            ('PubMed 🇬🇧',         self.search_pubmed,          topic_en, max_per_source),
            ('CrossRef 🇪🇸',       self.search_crossref,        topic_es, max_per_source // 2),
            ('CrossRef 🇬🇧',       self.search_crossref,        topic_en, max_per_source // 2),
            ('CrossRef 🇧🇷',       self.search_crossref,        topic_pt, max_per_source // 2),
            ('Semantic Scholar 🇬🇧',self.search_semantic_scholar,topic_en, max_per_source),
            ('OpenAlex 🇪🇸',       self.search_openalex,        topic_es, max_per_source // 2),
            ('OpenAlex 🇬🇧',       self.search_openalex,        topic_en, max_per_source // 2),
            ('OpenAlex 🇧🇷',       self.search_openalex,        topic_pt, max_per_source // 2),
            ('CORE 🇬🇧',           self.search_core,            topic_en, max_per_source // 2),
            ('Europe PMC 🇬🇧',     self.search_europe_pmc,      topic_en, max_per_source // 2),
            ('DOAJ 🇪🇸',           self.search_doaj,            topic_es, max_per_source // 2),
            ('DOAJ 🇬🇧',           self.search_doaj,            topic_en, max_per_source // 2),
            ('DOAJ 🇧🇷',           self.search_doaj,            topic_pt, max_per_source // 2),
            ('arXiv 🇬🇧',          self.search_arxiv,           topic_en, max_per_source // 2),
            ('SciELO 🇪🇸',         self.search_scielo,          topic_es, max_per_source // 2),
            ('SciELO 🇧🇷',         self.search_scielo,          topic_pt, max_per_source // 2),
        ]

        total_steps = len(search_plan)
        for i, (name, fn, query, limit) in enumerate(search_plan):
            if progress_callback:
                progress_callback(f"🔍 {name} — {query[:40]}", (i + 1) / total_steps)
            try:
                res = fn(query, limit)
                all_results.extend(res)
                base_key = name.split(' ')[0]  # e.g. "Google"
                sources_count[base_key] = sources_count.get(base_key, 0) + len(res)
            except Exception:
                pass
            time.sleep(0.4)

        # Deduplicar por título
        unique_results = []
        seen_titles = set()
        for paper in all_results:
            title_key = paper['title'].lower()[:50]
            if title_key not in seen_titles:
                seen_titles.add(title_key)
                unique_results.append(paper)

        lang_count = {'en': 0, 'es': 0, 'pt': 0, 'multi': 0, 'other': 0}
        for paper in unique_results:
            lang = paper.get('language', 'en')[:5].lower()
            if lang in lang_count:
                lang_count[lang] += 1
            elif lang[:2] in lang_count:
                lang_count[lang[:2]] += 1
            else:
                lang_count['other'] += 1

        return {
            'all_papers': unique_results,
            'total': len(unique_results),
            'by_source': sources_count,
            'by_language': lang_count,
            'topics_used': topics_by_lang,
        }


# ============================================================
# FORMATEADOR APA 7
# ============================================================

class APA7Formatter:
    """Formateador de citas y referencias en estilo APA 7"""

    @staticmethod
    def format_in_text_citation(paper: Dict) -> str:
        authors = paper.get('authors', [])
        year = paper.get('year', 's.f.')
        if not authors:
            title = paper.get('title', 'Sin título')[:30]
            return f'("{title}...", {year})'
        if len(authors) == 1:
            return f"{authors[0]['family']} ({year})"
        elif len(authors) == 2:
            return f"{authors[0]['family']} y {authors[1]['family']} ({year})"
        else:
            return f"{authors[0]['family']} et al. ({year})"

    @staticmethod
    def format_authors_reference(authors: List[Dict]) -> str:
        if not authors:
            return "Autor desconocido"
        formatted = []
        for author in authors[:20]:
            family = author.get('family', '')
            initial = author.get('initial', '')
            if family:
                formatted.append(f"{family}, {initial}" if initial else family)
        if not formatted:
            return "Autor desconocido"
        elif len(formatted) == 1:
            return formatted[0]
        elif len(formatted) == 2:
            return f"{formatted[0]} y {formatted[1]}"
        else:
            return ", ".join(formatted[:-1]) + ", y " + formatted[-1]

    @staticmethod
    def format_reference(paper: Dict) -> str:
        authors_str = APA7Formatter.format_authors_reference(paper.get('authors', []))
        year = paper.get('year', 's.f.')
        title = paper.get('title', 'Sin título')
        pub_type = paper.get('type', 'journal')

        if pub_type == 'journal':
            journal = paper.get('journal', '')
            volume = paper.get('volume', '')
            issue = paper.get('issue', '')
            pages = paper.get('pages', '')
            doi = paper.get('doi', '')
            pmid = paper.get('pmid', '')
            ref = f"{authors_str} ({year}). {title}."
            if journal:
                ref += f" {journal}"
                if volume:
                    ref += f", {volume}"
                    if issue:
                        ref += f"({issue})"
                if pages:
                    ref += f", {pages}"
                ref += "."
            if doi:
                ref += f" https://doi.org/{doi}"
            elif pmid:
                ref += f" https://pubmed.ncbi.nlm.nih.gov/{pmid}/"
            return ref
        elif pub_type == 'thesis':
            publisher = paper.get('publisher', 'Universidad')
            doi = paper.get('doi', '')
            ref = f"{authors_str} ({year}). {title} [Tesis doctoral, {publisher}]."
            if doi:
                ref += f" https://doi.org/{doi}"
            return ref
        elif pub_type == 'book':
            publisher = paper.get('publisher', '')
            doi = paper.get('doi', '')
            ref = f"{authors_str} ({year}). {title}."
            if publisher:
                ref += f" {publisher}."
            if doi:
                ref += f" https://doi.org/{doi}"
            return ref
        elif pub_type == 'preprint':
            arxiv_id = paper.get('arxiv_id', '')
            ref = f"{authors_str} ({year}). {title}. arXiv."
            if arxiv_id:
                ref += f" https://arxiv.org/abs/{arxiv_id}"
            return ref
        else:
            doi = paper.get('doi', '')
            ref = f"{authors_str} ({year}). {title}."
            if doi:
                ref += f" https://doi.org/{doi}"
            return ref


# ============================================================
# AGENTE ESCRITOR APA 7
# ============================================================

class WriterAgentAPA7:
    """Agente de escritura - Genera artículos Q1-Q4"""

    SPECS = {
        'Q1': {'refs': 80, 'sections': ['Introducción', 'Marco Teórico', 'Metodología', 'Resultados', 'Discusión', 'Implicaciones', 'Conclusiones']},
        'Q2': {'refs': 50, 'sections': ['Introducción', 'Revisión de Literatura', 'Metodología', 'Resultados', 'Discusión', 'Conclusiones']},
        'Q3': {'refs': 35, 'sections': ['Introducción', 'Revisión de Literatura', 'Metodología', 'Resultados y Discusión', 'Conclusiones']},
        'Q4': {'refs': 20, 'sections': ['Introducción', 'Revisión de Literatura', 'Análisis', 'Conclusiones']},
    }

    def __init__(self, llm_client: LLMClient):
        self.llm = llm_client
        self.formatter = APA7Formatter()

    def _prepare_citations_context(self, papers: List[Dict], limit: int = 30) -> str:
        citations = []
        for i, paper in enumerate(papers[:limit], 1):
            cite = self.formatter.format_in_text_citation(paper)
            title = paper.get('title', '')[:60]
            citations.append(f"{i}. {cite} - \"{title}...\"")
        return "\n".join(citations)

    def write_article(self, topic: str, papers: List[Dict], quartile: str,
                      progress_callback=None, topics_by_lang: Dict = None) -> Dict:
        spec = self.SPECS.get(quartile, self.SPECS['Q2'])

        # Contexto trilingüe para el LLM
        topic_en = topics_by_lang.get('en', topic) if topics_by_lang else topic
        topic_pt = topics_by_lang.get('pt', topic) if topics_by_lang else topic
        topic_es = topics_by_lang.get('es', topic) if topics_by_lang else topic

        papers_list = [f"- {self.formatter.format_in_text_citation(p)}: {p['title'][:80]} [{p.get('language','en').upper()}]"
                       for p in papers[:20] if p.get('title')]
        citations_context = self._prepare_citations_context(papers)

        if progress_callback:
            progress_callback(f"🧠 Analizando {len(papers)} artículos en 3 idiomas ({quartile})...")
        self.llm.generate(
            prompt=f"Tema ES: {topic_es} | EN: {topic_en} | PT: {topic_pt}\n\nArtículos:\n{chr(10).join(papers_list[:20])}\n\nIdentifica 3-4 temas principales y tendencias.",
            system="Eres un experto en revisiones sistemáticas.",
            temperature=0.3, max_tokens=400
        )

        if progress_callback:
            progress_callback(f"📝 Generando título ({quartile})...")
        title = self.llm.generate(
            prompt=f"Genera un título académico en ESPAÑOL para una revisión sistemática sobre: {topic_es}\nEl tema en inglés es: {topic_en}\nRequisitos:\n- 10-20 palabras\n- En español\n- Claro y descriptivo\n\nResponde SOLO con el título.",
            temperature=0.7, max_tokens=60
        ).strip().strip('"').strip("'")

        if progress_callback:
            progress_callback(f"📝 Generando abstract ({quartile})...")
        abstract = self.llm.generate(
            prompt=f"""Escribe un resumen académico de 200 palabras EN ESPAÑOL para: \"{title}\"

Esta revisión sistemática sintetizó artículos académicos en español, inglés y portugués.
Incluye: objetivo, metodología (búsqueda trilingüe en 10 bases de datos), hallazgos principales y conclusiones.
Escribe en español académico formal.""",
            temperature=0.4, max_tokens=350
        )

        if progress_callback:
            progress_callback(f"📝 Generando palabras clave ({quartile})...")
        keywords = self.llm.generate(
            prompt=f"Genera 5 palabras clave en español para: {topic_es}\nResponde SOLO con las 5 palabras separadas por comas.",
            temperature=0.5, max_tokens=60
        ).strip()

        sections = {}
        for i, section_name in enumerate(spec['sections'], 1):
            if progress_callback:
                progress_callback(f"📝 Sección {i}/{len(spec['sections'])}: {section_name} ({quartile})...")
            sections[section_name] = self.llm.generate(
                prompt=f"""Escribe la sección "{section_name}" EN ESPAÑOL para una revisión sistemática sobre "{topic_es}".
Título: {title}

NOTA: Esta revisión integra artículos en español, inglés y portugués. El texto debe estar en español pero puede citar artículos en cualquier idioma.

CITAS DISPONIBLES (APA 7 — artículos en ES/EN/PT):
{citations_context}

INSTRUCCIONES:
- 400-600 palabras EN ESPAÑOL académico
- Usa formato APA 7: Autor (año) o Autor et al. (año)
- Incluye 4-6 citas de la lista (pueden ser de cualquier idioma)
- Integra hallazgos de artículos en inglés y portugués traduciendo sus ideas al español
- NO incluir el título de la sección""",
                system="Eres un investigador experto en revisiones sistemáticas trilingües. Escribes en español integrando literatura internacional.",
                temperature=0.4, max_tokens=1000
            )

        if progress_callback:
            progress_callback(f"📚 Compilando referencias ({quartile})...")
        references = []
        used_titles = set()
        for paper in papers[:spec['refs']]:
            if not paper.get('title') or not paper.get('authors'):
                continue
            title_lower = paper['title'].lower()[:50]
            if title_lower in used_titles:
                continue
            used_titles.add(title_lower)
            ref = self.formatter.format_reference(paper)
            references.append({
                'formatted': ref,
                'year': paper.get('year', 9999),
                'author': paper['authors'][0]['family'] if paper['authors'] else 'ZZZ'
            })

        references.sort(key=lambda x: (x['author'].lower(), x['year']))

        return {
            'title': title,
            'abstract': abstract,
            'keywords': keywords,
            'sections': sections,
            'references': [r['formatted'] for r in references],
            'metadata': {
                'quartile': quartile,
                'refs': len(references),
                'date': datetime.now().isoformat(),
                'topic': topic,
                'citation_style': 'APA 7',
                'sources': '10 bases de datos'
            }
        }


# ============================================================
# FUNCIONES DE GUARDADO
# ============================================================

def save_to_docx_apa7(article: Dict, topic: str, quartile: str, output_dir: str = ".") -> str:
    clean_topic = re.sub(r'[^a-zA-Z0-9\s]', '', topic)[:30].replace(' ', '_')
    filename = f"{output_dir}/revision_APA7_{quartile}_{clean_topic}.docx"

    doc = Document()
    for section in doc.sections:
        section.top_margin = Inches(1)
        section.bottom_margin = Inches(1)
        section.left_margin = Inches(1)
        section.right_margin = Inches(1)

    title_para = doc.add_paragraph()
    title_para.alignment = WD_ALIGN_PARAGRAPH.CENTER
    title_run = title_para.add_run(article['title'])
    title_run.bold = True
    title_run.font.size = Pt(14)
    title_run.font.name = 'Times New Roman'

    doc.add_paragraph()
    abstract_title = doc.add_paragraph()
    abstract_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    abstract_run = abstract_title.add_run('Resumen')
    abstract_run.bold = True
    abstract_run.font.size = Pt(12)
    abstract_run.font.name = 'Times New Roman'

    abstract_para = doc.add_paragraph(article['abstract'])
    for run in abstract_para.runs:
        run.font.name = 'Times New Roman'
        run.font.size = Pt(12)

    kw_para = doc.add_paragraph()
    kw_para.paragraph_format.first_line_indent = Inches(0.5)
    kw_run = kw_para.add_run('Palabras clave: ')
    kw_run.italic = True
    kw_run.font.name = 'Times New Roman'
    kw_content = kw_para.add_run(article['keywords'])
    kw_content.font.name = 'Times New Roman'

    doc.add_page_break()

    for section_name, content in article['sections'].items():
        section_title = doc.add_paragraph()
        section_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
        section_run = section_title.add_run(section_name)
        section_run.bold = True
        section_run.font.name = 'Times New Roman'
        section_run.font.size = Pt(12)

        for para_text in content.split('\n\n'):
            if para_text.strip():
                para = doc.add_paragraph(para_text.strip())
                para.paragraph_format.first_line_indent = Inches(0.5)
                para.paragraph_format.line_spacing = 2.0
                para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
                for run in para.runs:
                    run.font.name = 'Times New Roman'
                    run.font.size = Pt(12)

    doc.add_page_break()
    ref_title = doc.add_paragraph()
    ref_title.alignment = WD_ALIGN_PARAGRAPH.CENTER
    ref_run = ref_title.add_run('Referencias')
    ref_run.bold = True
    ref_run.font.name = 'Times New Roman'
    ref_run.font.size = Pt(12)

    for ref in article['references']:
        ref_para = doc.add_paragraph(ref)
        ref_para.paragraph_format.left_indent = Inches(0.5)
        ref_para.paragraph_format.first_line_indent = Inches(-0.5)
        ref_para.paragraph_format.line_spacing = 2.0
        for run in ref_para.runs:
            run.font.name = 'Times New Roman'
            run.font.size = Pt(12)

    doc.save(filename)
    return filename
