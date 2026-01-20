from typing import Optional
import httpx

from leadgen.config import settings
from leadgen.config.logging import get_logger

log = get_logger(__name__)


class AICompanyNormalizer:
    """Uses OpenAI to normalize company names for better DaData matching."""
    
    def __init__(self):
        self.api_key = settings.openai_api_key
        self.client = httpx.AsyncClient(
            base_url='https://api.openai.com/v1',
            headers={
                'Authorization': f'Bearer {self.api_key}' if self.api_key else '',
                'Content-Type': 'application/json',
            },
            timeout=30.0,
        )
    
    async def normalize_company_name(self, raw_name: str) -> Optional[str]:
        """
        Normalize company name using GPT to improve DaData matching.
        
        Examples:
        - "М.Видео-Эльдорадо" -> "М.Видео"
        - "585, Золотой" -> "585 Золотой"
        - "Бристоль, сеть магазинов" -> "Бристоль"
        - "билайн" -> "Билайн" or "ПАО ВымпелКом"
        """
        if not self.api_key:
            log.warning('OpenAI API key not configured')
            return None
        
        try:
            response = await self.client.post(
                '/chat/completions',
                json={
                    'model': 'gpt-4o-mini',
                    'messages': [
                        {
                            'role': 'system',
                            'content': '''Ты помощник для нормализации названий компаний для поиска в базе DaData.
Твоя задача - преобразовать неформальное или сокращенное название компании в официальное юридическое название.

Правила:
1. Убери лишние слова типа "сеть магазинов", "розничная сеть" и т.д.
2. Исправь регистр букв
3. Если это известный бренд - верни официальное юридическое название компании
4. Убери лишние знаки препинания

Примеры:
- "М.Видео-Эльдорадо" -> "М.Видео"
- "585, Золотой" -> "585 Золотой"  
- "билайн" -> "ВымпелКом"
- "МТС" -> "МТС"
- "Бристоль, сеть магазинов" -> "Бристоль"
- "МАГНИТ, Розничная сеть" -> "Магнит"
- "Ростелеком" -> "Ростелеком"
- "Lamoda" -> "Lamoda"
- "Oniverse" -> "Calzedonia"

Отвечай ТОЛЬКО нормализованным названием, без пояснений.'''
                        },
                        {
                            'role': 'user',
                            'content': f'Нормализуй название компании: {raw_name}'
                        }
                    ],
                    'temperature': 0.1,
                    'max_tokens': 100,
                }
            )
            response.raise_for_status()
            data = response.json()
            
            normalized = data['choices'][0]['message']['content'].strip()
            normalized = normalized.strip('"\'')
            
            if normalized and normalized.lower() != raw_name.lower():
                log.info('Company name normalized', original=raw_name, normalized=normalized)
                return normalized
            
            return None
            
        except httpx.HTTPStatusError as e:
            log.error('OpenAI API error', status=e.response.status_code, error=str(e))
            return None
        except Exception as e:
            log.error('AI normalization failed', error=str(e))
            return None
    
    async def suggest_search_variants(self, raw_name: str) -> list[str]:
        """
        Generate multiple search variants for a company name.
        Returns list of possible names to try in DaData.
        """
        if not self.api_key:
            return []
        
        try:
            response = await self.client.post(
                '/chat/completions',
                json={
                    'model': 'gpt-4o-mini',
                    'messages': [
                        {
                            'role': 'system',
                            'content': '''Сгенерируй варианты названий компании для поиска в базе юридических лиц.
Верни JSON массив из 3-5 вариантов названий, от наиболее вероятного к менее вероятному.

Примеры:
Вход: "билайн"
Выход: ["ВымпелКом", "Билайн", "ПАО ВымпелКом"]

Вход: "М.Видео-Эльдорадо"  
Выход: ["М.Видео", "Эльдорадо", "М Видео"]

Отвечай ТОЛЬКО JSON массивом, без пояснений.'''
                        },
                        {
                            'role': 'user',
                            'content': raw_name
                        }
                    ],
                    'temperature': 0.2,
                    'max_tokens': 200,
                }
            )
            response.raise_for_status()
            data = response.json()
            
            content = data['choices'][0]['message']['content'].strip()
            
            import json
            try:
                variants = json.loads(content)
                if isinstance(variants, list):
                    log.info('Generated search variants', original=raw_name, variants=variants)
                    return variants[:5]
            except json.JSONDecodeError:
                pass
            
            return []
            
        except Exception as e:
            log.error('AI variant generation failed', error=str(e))
            return []
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
