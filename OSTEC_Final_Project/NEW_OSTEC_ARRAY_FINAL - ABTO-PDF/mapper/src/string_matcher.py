# src/string_matcher.py

import rapidfuzz
from typing import Set, Optional
from .config_ import AppConfig
from .app_logger_ import AppLogger

class StringMatcher:
    '''
    Определяет артикул Остек из таблицы сопоставлений, 
    имеющий наибольшую степень соответствия поданному артикулу конкурента
    '''
    def __init__(self, config: AppConfig, logger: AppLogger) -> None:
        self.config = config
        self.logger = logger

    def match_strings(self, query_partnumber: str, matching_partnumbers: Set[str]) -> Optional[str]:
        '''
        Определяет строку из множества строк (артикулы Остек), 
        имеющую наибольшую степень соответствия поданной строке (артикул конкурента)
        Args:
            query_partnumber:  Входящая строка с артикулом конкурента
            matching_partnumbers: множество артикулов Остек из Excel-таблицы
        Returns:
            best_match: Строка из множества с наибольшей степенью соответствия поданной строке
            и при этом степень ее соответствия поданной строке была выше заданного порога
            или None в противном случае 
        '''
        self.logger.info(f"StringMatcher: полного соответствия для {query_partnumber} не найдено.")
        self.logger.info(f"StringMatcher: начало поиска приближенного соответствия для {query_partnumber}.")
        best_match = rapidfuzz.process.extractOne(
            query_partnumber,
            matching_partnumbers,
            scorer=rapidfuzz.fuzz.WRatio,
            processor=rapidfuzz.utils.default_process
        )
        if best_match[1] >= self.config.ARTICLE_SIMILARITY_THRESHOLD:
            self.logger.info(f"StringMatcher: найдено совпадение для строки {best_match[0]} со степенью соответствия {best_match[1]}.")
            return best_match[0]
        else:
            self.logger.info(f"StringMatcher: найдено совпадение для строки {best_match[0]} со степенью соответствия ниже допустимого порога {best_match[1]}.")
            return None        
