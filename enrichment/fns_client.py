"""FNS API client for company enrichment."""
import aiohttp
from typing import Optional
from leadgen.config.logging import get_logger

log = get_logger(__name__)

FNS_API_KEY = '0775208fa2bb3c5137cc92b8fb9fa59e17b540e3'
FNS_BASE_URL = 'https://api-fns.ru/api'


class FNSClient:
    """Client for FNS API (api-fns.ru)."""
    
    def __init__(self, api_key: str = FNS_API_KEY):
        self.api_key = api_key
        self.session: Optional[aiohttp.ClientSession] = None
    
    async def _get_session(self) -> aiohttp.ClientSession:
        if self.session is None or self.session.closed:
            self.session = aiohttp.ClientSession()
        return self.session
    
    async def close(self):
        if self.session and not self.session.closed:
            await self.session.close()
    
    async def search_company(self, query: str) -> Optional[dict]:
        """Search company by name. Returns first match with INN."""
        session = await self._get_session()
        url = f'{FNS_BASE_URL}/search'
        params = {
            'q': query,
            'key': self.api_key
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    items = data.get('items', [])
                    log.debug('FNS search completed', query=query, count=len(items))
                    if items:
                        return items[0]
                else:
                    log.error('FNS search failed', status=response.status)
        except Exception as e:
            log.error('FNS search error', error=str(e))
        
        return None
    
    async def get_company_by_inn(self, inn: str) -> Optional[dict]:
        """Get full company data from EGRUL by INN."""
        session = await self._get_session()
        url = f'{FNS_BASE_URL}/egr'
        params = {
            'req': inn,
            'key': self.api_key
        }
        
        try:
            async with session.get(url, params=params) as response:
                if response.status == 200:
                    data = await response.json()
                    items = data.get('items', [])
                    log.debug('FNS egr completed', inn=inn, count=len(items))
                    if items:
                        return items[0]
                else:
                    log.error('FNS egr failed', status=response.status)
        except Exception as e:
            log.error('FNS egr error', error=str(e))
        
        return None
    
    def parse_company_data(self, raw_data: dict) -> dict:
        """Parse FNS response into normalized company data."""
        ul = raw_data.get('ЮЛ', {})
        if not ul:
            ip = raw_data.get('ИП', {})
            if ip:
                return self._parse_ip_data(ip)
            return {}
        
        return self._parse_ul_data(ul)
    
    def _parse_ul_data(self, ul: dict) -> dict:
        """Parse legal entity (ЮЛ) data."""
        address_data = ul.get('Адрес', {})
        if isinstance(address_data, list):
            address_data = address_data[0] if address_data else {}
        director_data = ul.get('Руководитель', {})
        if isinstance(director_data, list):
            director_data = director_data[0] if director_data else {}
        founders_raw = ul.get('Учредители', [])
        main_activity = ul.get('ОснВидДеят', {})
        if isinstance(main_activity, list):
            main_activity = main_activity[0] if main_activity else {}
        extra_activities = ul.get('ДопВидДеят', [])
        open_data = ul.get('ОткрСведения', {})
        if isinstance(open_data, list):
            open_data = open_data[0] if open_data else {}
        capital_data = ul.get('Капитал', {})
        if isinstance(capital_data, list):
            capital_data = capital_data[0] if capital_data else {}
        contacts = ul.get('Контакты', {})
        if isinstance(contacts, list):
            contacts = contacts[0] if contacts else {}
        
        founders = []
        for f in founders_raw:
            founder_info = f.get('УчрФЛ') or f.get('УчрЮЛРФ') or f.get('УчрЮЛИн') or {}
            founders.append({
                'name': founder_info.get('ФИОПолн') or founder_info.get('НаимПолнЮЛ'),
                'inn': founder_info.get('ИННФЛ') or founder_info.get('ИНН'),
                'share': float(f.get('Процент', 0)) if f.get('Процент') else None,
                'sum_uk': float(f.get('СуммаУК', 0)) if f.get('СуммаУК') else None,
                'type': 'fl' if f.get('УчрФЛ') else 'ul'
            })
        
        taxes = []
        for tax in open_data.get('Налоги', []):
            taxes.append({
                'name': tax.get('НаимНалог'),
                'paid': float(tax.get('СумУплНал', 0)) if tax.get('СумУплНал') else 0,
                'debt': float(tax.get('ОбщСумНедоим', 0)) if tax.get('ОбщСумНедоим') else 0
            })
        
        activities = []
        if main_activity:
            activities.append({
                'code': main_activity.get('Код'),
                'name': main_activity.get('Текст'),
                'main': True
            })
        for act in extra_activities[:10]:
            activities.append({
                'code': act.get('Код'),
                'name': act.get('Текст'),
                'main': False
            })
        
        phones = contacts.get('Телефон', [])
        emails = contacts.get('e-mail', [])
        websites = contacts.get('Сайт', [])
        
        return {
            'inn': ul.get('ИНН'),
            'kpp': ul.get('КПП'),
            'ogrn': ul.get('ОГРН'),
            'ogrn_date': ul.get('ДатаОГРН'),
            'registration_date': ul.get('ДатаРег'),
            'okopf': ul.get('ОКОПФ'),
            'okopf_code': ul.get('КодОКОПФ'),
            'status': ul.get('Статус'),
            'name_short': ul.get('НаимСокрЮЛ'),
            'name_full': ul.get('НаимПолнЮЛ'),
            'address': address_data.get('АдресПолн'),
            'address_region': address_data.get('КодРегион'),
            'director_name': director_data.get('ФИОПолн'),
            'director_position': director_data.get('Должн'),
            'director_inn': director_data.get('ИННФЛ'),
            'founders': founders,
            'capital_type': capital_data.get('ВидКап'),
            'capital_sum': float(capital_data.get('СумКап', 0)) if capital_data.get('СумКап') else None,
            'employee_count': int(open_data.get('КолРаб', 0)) if open_data.get('КолРаб') else None,
            'income': float(open_data.get('СумДоход', 0)) if open_data.get('СумДоход') else None,
            'expense': float(open_data.get('СумРасход', 0)) if open_data.get('СумРасход') else None,
            'taxes': taxes,
            'activities': activities,
            'okved': main_activity.get('Код'),
            'okved_name': main_activity.get('Текст'),
            'phones': phones[:3] if phones else [],
            'emails': emails[:3] if emails else [],
            'websites': websites[:3] if websites else [],
            'tax_system': open_data.get('СведСНР'),
            'open_data_date': open_data.get('Дата'),
            'entity_type': 'ul'
        }
    
    def _parse_ip_data(self, ip: dict) -> dict:
        """Parse individual entrepreneur (ИП) data."""
        address_data = ip.get('Адрес', {})
        main_activity = ip.get('ОснВидДеят', {})
        open_data = ip.get('ОткрСведения', {})
        
        return {
            'inn': ip.get('ИННФЛ'),
            'ogrn': ip.get('ОГРНИП'),
            'registration_date': ip.get('ДатаОГРНИП'),
            'status': ip.get('Статус'),
            'name_short': ip.get('ФИОПолн'),
            'name_full': ip.get('ФИОПолн'),
            'address': address_data.get('АдресПолн'),
            'address_region': address_data.get('КодРегион'),
            'director_name': ip.get('ФИОПолн'),
            'director_position': 'Индивидуальный предприниматель',
            'founders': [],
            'employee_count': int(open_data.get('КолРаб', 0)) if open_data.get('КолРаб') else None,
            'income': float(open_data.get('СумДоход', 0)) if open_data.get('СумДоход') else None,
            'expense': float(open_data.get('СумРасход', 0)) if open_data.get('СумРасход') else None,
            'taxes': [],
            'activities': [{
                'code': main_activity.get('Код'),
                'name': main_activity.get('Текст'),
                'main': True
            }] if main_activity else [],
            'okved': main_activity.get('Код'),
            'okved_name': main_activity.get('Текст'),
            'entity_type': 'ip'
        }
    
    async def get_person_by_inn(self, inn: str) -> Optional[dict]:
        """Get person data by INN (физлицо)."""
        # First get EGR data (for IP info)
        egr_data = await self.get_company_by_inn(inn)
        
        # Then search to find related companies
        search_results = await self._search_by_inn(inn)
        
        return {
            'egr': egr_data,
            'search': search_results
        }
    
    async def _search_by_inn(self, inn: str) -> list:
        """Search for all entities related to INN."""
        try:
            async with self.session.get(
                f'{self.BASE_URL}/search',
                params={'q': inn, 'key': FNS_API_KEY}
            ) as resp:
                data = await resp.json()
                items = data.get('items', [])
                log.debug('FNS search by INN completed', inn=inn, count=len(items))
                return items
        except Exception as e:
            log.error('FNS search by INN failed', inn=inn, error=str(e))
            return []
    
    def parse_person_data(self, raw_data: dict) -> dict:
        """Parse person data from FNS response."""
        egr = raw_data.get('egr') or {}
        search = raw_data.get('search') or []
        
        # Parse IP data if exists
        ip_data = egr.get('ИП', {}) if egr else {}
        
        full_name = None
        ogrnip = None
        ip_status = None
        ip_reg_date = None
        ip_term_date = None
        ip_address = None
        ip_okved = None
        ip_okved_name = None
        email = None
        
        if ip_data:
            full_name = ip_data.get('ФИОПолн')
            ogrnip = ip_data.get('ОГРНИП')
            ip_status = ip_data.get('Статус')
            ip_reg_date = ip_data.get('ДатаОГРНИП')
            ip_term_date = ip_data.get('ДатаПрworking') or ip_data.get('ДатаПрекр')
            
            address = ip_data.get('Адрес', {})
            if isinstance(address, list):
                address = address[0] if address else {}
            ip_address = address.get('АдресПолн')
            
            main_activity = ip_data.get('ОснВидДеят', {})
            if isinstance(main_activity, list):
                main_activity = main_activity[0] if main_activity else {}
            ip_okved = main_activity.get('Код')
            ip_okved_name = main_activity.get('Текст')
            
            # Get email from history
            history = ip_data.get('История', {})
            email_history = history.get('E-mail', {})
            if email_history:
                # Get latest email
                emails = list(email_history.values())
                if emails:
                    email = emails[-1]
        
        # Parse related companies from search
        related_companies = []
        for item in search:
            ul = item.get('ЮЛ', {})
            ip = item.get('ИП', {})
            
            if ul:
                related_companies.append({
                    'inn': ul.get('ИНН'),
                    'ogrn': ul.get('ОГРН'),
                    'name': ul.get('НаимСокрЮЛ') or ul.get('НаимПолнЮЛ'),
                    'status': ul.get('Статус'),
                    'address': ul.get('АдресПолн'),
                    'activity': ul.get('ОснВидДеят'),
                    'role': ul.get('ГдеНайдено'),
                    'type': 'ul'
                })
            elif ip:
                # Skip self IP record
                if not full_name:
                    full_name = ip.get('ФИОПолн')
                related_companies.append({
                    'inn': ip.get('ИНН'),
                    'ogrn': ip.get('ОГРН'),
                    'name': ip.get('ФИОПолн'),
                    'status': ip.get('Статус'),
                    'address': ip.get('АдресПолн'),
                    'activity': ip.get('ОснВидДеят'),
                    'role': ip.get('ГдеНайдено'),
                    'type': 'ip'
                })
        
        return {
            'full_name': full_name,
            'ogrnip': ogrnip,
            'ip_status': ip_status,
            'ip_registration_date': ip_reg_date,
            'ip_termination_date': ip_term_date,
            'ip_address': ip_address,
            'ip_okved': ip_okved,
            'ip_okved_name': ip_okved_name,
            'email': email,
            'related_companies': related_companies
        }
    
    async def identify_company(self, company_name: str) -> Optional[dict]:
        """Full identification flow: search by name, then get full data by INN."""
        search_result = await self.search_company(company_name)
        if not search_result:
            log.warning('Company not found in FNS', name=company_name)
            return None
        
        # Search returns data in ЮЛ or ИП structure
        ul = search_result.get('ЮЛ', {})
        ip = search_result.get('ИП', {})
        inn = ul.get('ИНН') or ip.get('ИННФЛ') or search_result.get('ИНН') or search_result.get('ИННФЛ')
        if not inn:
            log.warning('No INN in search result', name=company_name, result=search_result)
            return None
        
        full_data = await self.get_company_by_inn(inn)
        if not full_data:
            log.warning('Failed to get full data by INN', inn=inn)
            return None
        
        return self.parse_company_data(full_data)
