# src/string_matcher.py

import rapidfuzz
from typing import Set, Optional

class StringMatcher:
    '''
    Определяет артикул Остек из таблицы сопоставлений, 
    имеющий наибольшую степень соответствия поданному артикулу конкурента
    '''
    def __init__(self, query_partnumber: str, matching_partnumbers: Set[str], partnumbers_similarity_threshold: int) -> None:
        self.query_partnumber = query_partnumber
        self.matching_partnumbers = matching_partnumbers    # Ostec partnumbers
        self.partnumbers_similarity_threshold = partnumbers_similarity_threshold

    def match_strings(self) -> Optional[str]:
        '''
        Определяет строку из множества строк, 
        имеющую наибольшую степень соответствия поданной строке
        Args:
        Returns:
            best_match: Строка из множества с наибольшей степенью соответствия поданной строке
            и при этом степень ее соответствия поданной строке была выше заданного порога
            или None в противном случае 
        '''
        best_match = rapidfuzz.process.extractOne(
            self.query_partnumber,
            self.matching_partnumbers,
            scorer=rapidfuzz.fuzz.WRatio,
            processor=rapidfuzz.utils.default_process
        )
        if best_match[1] >= self.partnumbers_similarity_threshold:
            return best_match[0]
