from typing import List, Optional
from difflib import SequenceMatcher

from leadgen.config.logging import get_logger
from leadgen.config.constants import EXCLUDED_STATUSES, EXCLUDED_OPF, DEFAULT_MIN_REVENUE

log = get_logger(__name__)


class MatchScorer:
    """Score and select best company match."""
    
    def __init__(self, min_revenue: int = DEFAULT_MIN_REVENUE):
        self.min_revenue = min_revenue
    
    def select_best(
        self,
        candidates: List[dict],
        target_name: str,
        target_description: str = None
    ) -> Optional[dict]:
        """
        Select best matching company from candidates.
        
        Scoring factors:
        1. Name similarity
        2. OKVED match with description
        3. Company status (active preferred)
        4. Revenue threshold
        """
        if not candidates:
            return None
        
        scored_candidates = []
        
        for candidate in candidates:
            score = self._calculate_score(candidate, target_name, target_description)
            if score > 0:
                candidate['score'] = score
                scored_candidates.append(candidate)
        
        if not scored_candidates:
            return None
        
        # Sort by score descending
        scored_candidates.sort(key=lambda x: x['score'], reverse=True)
        
        best = scored_candidates[0]
        log.debug('Best match selected', score=best['score'], name=best.get('value'))
        
        return best
    
    def _calculate_score(
        self,
        candidate: dict,
        target_name: str,
        target_description: str = None
    ) -> int:
        """Calculate match score for a candidate."""
        data = candidate.get('data', {})
        score = 0
        
        # Check exclusions
        status = data.get('state', {}).get('status', '')
        if status in EXCLUDED_STATUSES:
            return 0
        
        opf = data.get('opf', {}).get('short', '')
        if opf in EXCLUDED_OPF:
            return 0
        
        # Check revenue threshold
        revenue = data.get('finance', {}).get('income')
        if revenue and revenue < self.min_revenue:
            return 0
        
        # Name similarity (0-50 points)
        candidate_name = candidate.get('value', '')
        name_score = self._name_similarity(target_name, candidate_name) * 50
        score += int(name_score)
        
        # Active status bonus (20 points)
        if status == 'ACTIVE':
            score += 20
        
        # Revenue bonus (0-15 points)
        if revenue:
            if revenue >= 100_000_000:  # 100M+
                score += 15
            elif revenue >= 50_000_000:  # 50M+
                score += 10
            elif revenue >= 10_000_000:  # 10M+
                score += 5
        
        # OKVED match with description (0-15 points)
        if target_description:
            okved_name = data.get('okved_type', '')
            if okved_name:
                okved_score = self._name_similarity(target_description, okved_name) * 15
                score += int(okved_score)
        
        return score
    
    def _name_similarity(self, name1: str, name2: str) -> float:
        """Calculate name similarity ratio (0-1)."""
        if not name1 or not name2:
            return 0.0
        
        # Normalize names
        name1 = self._normalize_name(name1)
        name2 = self._normalize_name(name2)
        
        return SequenceMatcher(None, name1, name2).ratio()
    
    def _normalize_name(self, name: str) -> str:
        """Normalize company name for comparison."""
        name = name.lower()
        
        # Remove common prefixes/suffixes
        remove_words = [
            'ооо', 'оао', 'зао', 'пао', 'ип', 'нко',
            'общество с ограниченной ответственностью',
            'открытое акционерное общество',
            'закрытое акционерное общество',
            'публичное акционерное общество',
            'индивидуальный предприниматель',
            '"', "'", '«', '»', '-', '_',
        ]
        
        for word in remove_words:
            name = name.replace(word, '')
        
        # Remove extra spaces
        name = ' '.join(name.split())
        
        return name.strip()
