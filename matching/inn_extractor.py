import re
from typing import Optional, List

from leadgen.config.logging import get_logger

log = get_logger(__name__)


class INNExtractor:
    """Extract INN/OGRN from text."""
    
    # INN patterns
    INN_10_PATTERN = re.compile(r'\b(\d{10})\b')  # Legal entity
    INN_12_PATTERN = re.compile(r'\b(\d{12})\b')  # Individual
    
    # OGRN patterns
    OGRN_13_PATTERN = re.compile(r'\b(\d{13})\b')  # Legal entity
    OGRN_15_PATTERN = re.compile(r'\b(\d{15})\b')  # Individual entrepreneur
    
    # Keywords that indicate INN/OGRN
    INN_KEYWORDS = ['инн', 'inn', 'и.н.н.', 'идентификационный номер']
    OGRN_KEYWORDS = ['огрн', 'ogrn', 'о.г.р.н.', 'огрнип']
    
    def extract_inn(self, text: str) -> Optional[str]:
        """Extract INN from text."""
        if not text:
            return None
        
        text_lower = text.lower()
        
        # Look for INN with keyword
        for keyword in self.INN_KEYWORDS:
            if keyword in text_lower:
                # Find INN after keyword
                idx = text_lower.find(keyword)
                search_text = text[idx:idx+50]
                
                # Try 10-digit first (legal entity)
                match = self.INN_10_PATTERN.search(search_text)
                if match and self._validate_inn_10(match.group(1)):
                    return match.group(1)
                
                # Try 12-digit (individual)
                match = self.INN_12_PATTERN.search(search_text)
                if match and self._validate_inn_12(match.group(1)):
                    return match.group(1)
        
        # Try to find any valid INN in text
        for match in self.INN_10_PATTERN.finditer(text):
            if self._validate_inn_10(match.group(1)):
                return match.group(1)
        
        return None
    
    def extract_ogrn(self, text: str) -> Optional[str]:
        """Extract OGRN from text."""
        if not text:
            return None
        
        text_lower = text.lower()
        
        # Look for OGRN with keyword
        for keyword in self.OGRN_KEYWORDS:
            if keyword in text_lower:
                idx = text_lower.find(keyword)
                search_text = text[idx:idx+50]
                
                # Try 13-digit first (legal entity)
                match = self.OGRN_13_PATTERN.search(search_text)
                if match and self._validate_ogrn_13(match.group(1)):
                    return match.group(1)
                
                # Try 15-digit (individual entrepreneur)
                match = self.OGRN_15_PATTERN.search(search_text)
                if match and self._validate_ogrn_15(match.group(1)):
                    return match.group(1)
        
        return None
    
    def extract_all(self, text: str) -> dict:
        """Extract all INN and OGRN from text."""
        return {
            'inn': self.extract_inn(text),
            'ogrn': self.extract_ogrn(text),
        }
    
    def _validate_inn_10(self, inn: str) -> bool:
        """Validate 10-digit INN (legal entity)."""
        if len(inn) != 10:
            return False
        
        try:
            coefficients = [2, 4, 10, 3, 5, 9, 4, 6, 8]
            checksum = sum(int(inn[i]) * coefficients[i] for i in range(9))
            control = checksum % 11 % 10
            return control == int(inn[9])
        except (ValueError, IndexError):
            return False
    
    def _validate_inn_12(self, inn: str) -> bool:
        """Validate 12-digit INN (individual)."""
        if len(inn) != 12:
            return False
        
        try:
            # First control digit
            coefficients1 = [7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
            checksum1 = sum(int(inn[i]) * coefficients1[i] for i in range(10))
            control1 = checksum1 % 11 % 10
            
            # Second control digit
            coefficients2 = [3, 7, 2, 4, 10, 3, 5, 9, 4, 6, 8]
            checksum2 = sum(int(inn[i]) * coefficients2[i] for i in range(11))
            control2 = checksum2 % 11 % 10
            
            return control1 == int(inn[10]) and control2 == int(inn[11])
        except (ValueError, IndexError):
            return False
    
    def _validate_ogrn_13(self, ogrn: str) -> bool:
        """Validate 13-digit OGRN (legal entity)."""
        if len(ogrn) != 13:
            return False
        
        try:
            number = int(ogrn[:12])
            control = number % 11 % 10
            return control == int(ogrn[12])
        except (ValueError, IndexError):
            return False
    
    def _validate_ogrn_15(self, ogrn: str) -> bool:
        """Validate 15-digit OGRN (individual entrepreneur)."""
        if len(ogrn) != 15:
            return False
        
        try:
            number = int(ogrn[:14])
            control = number % 13 % 10
            return control == int(ogrn[14])
        except (ValueError, IndexError):
            return False
