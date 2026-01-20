from typing import Optional, List
import httpx
import json

from leadgen.config import settings
from leadgen.config.logging import get_logger

log = get_logger(__name__)


class AIContactMatcher:
    """Uses OpenAI to match VEKTOR results with director information."""
    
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
    
    async def extract_director_contacts(
        self,
        director_name: str,
        vektor_response: str,
        company_name: Optional[str] = None,
    ) -> dict:
        """
        Extract phone numbers for a specific director from VEKTOR response.
        
        VEKTOR often returns multiple matches for common names.
        This uses AI to find the most relevant match.
        
        Args:
            director_name: Full name of the director (e.g. "Иванов Иван Иванович")
            vektor_response: Raw response text from VEKTOR bot
            company_name: Optional company name for additional context
            
        Returns:
            Dict with phones list and confidence score
        """
        if not self.api_key:
            log.warning('OpenAI API key not configured for contact matching')
            return {'phones': [], 'confidence': 0, 'error': 'API key not configured'}
        
        if not vektor_response or len(vektor_response) < 10:
            return {'phones': [], 'confidence': 0, 'error': 'Empty VEKTOR response'}
        
        try:
            context = f'Компания: {company_name}' if company_name else ''
            
            response = await self.client.post(
                '/chat/completions',
                json={
                    'model': 'gpt-4o-mini',
                    'messages': [
                        {
                            'role': 'system',
                            'content': '''Ты помощник для извлечения контактных данных из результатов поиска.

Тебе дан ответ от бота пробива VEKTOR, который может содержать данные о нескольких людях с похожими именами.
Твоя задача - найти телефоны, которые наиболее вероятно принадлежат указанному человеку.

Правила:
1. Ищи точное или близкое совпадение ФИО
2. Учитывай контекст (компания, должность, регион)
3. Если есть несколько вариантов написания имени - это может быть один человек
4. Телефоны в формате 7XXXXXXXXXX или +7XXXXXXXXXX
5. Если уверенности нет - лучше вернуть пустой список

Отвечай ТОЛЬКО в формате JSON:
{
  "phones": ["+79001234567", "+79007654321"],
  "confidence": 0.8,
  "matched_name": "Найденное имя в базе",
  "reasoning": "Краткое пояснение почему это тот человек"
}

Если совпадений не найдено:
{
  "phones": [],
  "confidence": 0,
  "reasoning": "Причина"
}'''
                        },
                        {
                            'role': 'user',
                            'content': f'''Найди телефоны для директора: {director_name}
{context}

Ответ VEKTOR:
{vektor_response[:3000]}'''
                        }
                    ],
                    'temperature': 0.1,
                    'max_tokens': 500,
                }
            )
            response.raise_for_status()
            data = response.json()
            
            content = data['choices'][0]['message']['content'].strip()
            
            # Parse JSON response
            try:
                # Remove markdown code blocks if present
                if content.startswith('```'):
                    content = content.split('```')[1]
                    if content.startswith('json'):
                        content = content[4:]
                
                result = json.loads(content)
                
                phones = result.get('phones', [])
                confidence = result.get('confidence', 0)
                reasoning = result.get('reasoning', '')
                matched_name = result.get('matched_name', '')
                
                # Normalize phones
                normalized_phones = []
                for phone in phones:
                    normalized = self._normalize_phone(phone)
                    if normalized:
                        normalized_phones.append(normalized)
                
                log.info(
                    'AI contact matching completed',
                    director=director_name,
                    phones_found=len(normalized_phones),
                    confidence=confidence,
                    matched_name=matched_name,
                )
                
                return {
                    'phones': normalized_phones,
                    'confidence': confidence,
                    'matched_name': matched_name,
                    'reasoning': reasoning,
                }
                
            except json.JSONDecodeError as e:
                log.error('Failed to parse AI response', error=str(e), content=content[:200])
                return {'phones': [], 'confidence': 0, 'error': 'Failed to parse AI response'}
            
        except httpx.HTTPStatusError as e:
            log.error('OpenAI API error', status=e.response.status_code, error=str(e))
            return {'phones': [], 'confidence': 0, 'error': f'API error: {e.response.status_code}'}
        except Exception as e:
            log.error('AI contact matching failed', error=str(e))
            return {'phones': [], 'confidence': 0, 'error': str(e)}
    
    def _normalize_phone(self, phone: str) -> Optional[str]:
        """Normalize phone number to +7XXXXXXXXXX format."""
        import re
        digits = re.sub(r'\D', '', phone)
        
        if len(digits) == 11:
            if digits[0] in ('7', '8'):
                return f'+7{digits[1:]}'
        elif len(digits) == 10:
            return f'+7{digits}'
        
        return None
    
    async def close(self):
        """Close HTTP client."""
        await self.client.aclose()
