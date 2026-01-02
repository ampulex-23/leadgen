import pytest
from leadgen.matching.scoring import MatchScorer


class TestMatchScorer:
    """Tests for company matching scorer."""
    
    def setup_method(self):
        self.scorer = MatchScorer(min_revenue=5_000_000)
    
    def test_select_best_single_candidate(self):
        """Single candidate should be selected."""
        candidates = [
            {
                'value': 'ООО Ромашка',
                'data': {
                    'inn': '7707083893',
                    'state': {'status': 'ACTIVE'},
                    'finance': {'income': 10_000_000},
                }
            }
        ]
        
        result = self.scorer.select_best(candidates, 'Ромашка')
        assert result is not None
        assert result['data']['inn'] == '7707083893'
    
    def test_exclude_liquidated(self):
        """Liquidated companies should be excluded."""
        candidates = [
            {
                'value': 'ООО Ромашка',
                'data': {
                    'inn': '7707083893',
                    'state': {'status': 'LIQUIDATED'},
                }
            }
        ]
        
        result = self.scorer.select_best(candidates, 'Ромашка')
        assert result is None
    
    def test_exclude_low_revenue(self):
        """Companies below revenue threshold should be excluded."""
        candidates = [
            {
                'value': 'ООО Ромашка',
                'data': {
                    'inn': '7707083893',
                    'state': {'status': 'ACTIVE'},
                    'finance': {'income': 1_000_000},  # Below 5M threshold
                }
            }
        ]
        
        result = self.scorer.select_best(candidates, 'Ромашка')
        assert result is None
    
    def test_prefer_active_status(self):
        """Active companies should score higher."""
        candidates = [
            {
                'value': 'ООО Ромашка',
                'data': {
                    'inn': '1111111111',
                    'state': {'status': 'REORGANIZING'},
                    'finance': {'income': 10_000_000},
                }
            },
            {
                'value': 'ООО Ромашка',
                'data': {
                    'inn': '2222222222',
                    'state': {'status': 'ACTIVE'},
                    'finance': {'income': 10_000_000},
                }
            }
        ]
        
        result = self.scorer.select_best(candidates, 'Ромашка')
        assert result['data']['inn'] == '2222222222'
    
    def test_name_similarity(self):
        """Better name match should score higher."""
        candidates = [
            {
                'value': 'ООО Ромашка Плюс',
                'data': {
                    'inn': '1111111111',
                    'state': {'status': 'ACTIVE'},
                }
            },
            {
                'value': 'ООО Ромашка',
                'data': {
                    'inn': '2222222222',
                    'state': {'status': 'ACTIVE'},
                }
            }
        ]
        
        result = self.scorer.select_best(candidates, 'Ромашка')
        assert result['data']['inn'] == '2222222222'
    
    def test_normalize_name(self):
        """Name normalization should work correctly."""
        assert self.scorer._normalize_name('ООО "Ромашка"') == 'ромашка'
        assert self.scorer._normalize_name('ЗАО Ромашка-Плюс') == 'ромашка плюс'
    
    def test_empty_candidates(self):
        """Empty candidates list should return None."""
        result = self.scorer.select_best([], 'Ромашка')
        assert result is None


if __name__ == '__main__':
    pytest.main([__file__, '-v'])
