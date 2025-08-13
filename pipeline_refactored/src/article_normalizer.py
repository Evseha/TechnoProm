# src/article_normalizer.py
import re
from typing import List, Optional, Pattern
from .config_ import AppConfig

class ArticleNormalizer:
    """
    Сервис для очистки и нормализации строки артикула.
    Инкапсулирует все шаги по приведению артикула к единому стандарту.
    Не зависит от pandas, работает с обычными строками.
    """
    def __init__(self, config: AppConfig, logger=None):
        self.config: AppConfig = config
        self.logger = logger
        self.cyrillic_map: dict[str, str] = self.config.CYRILLIC_TO_LATIN_MAP
        
        # Предкомпилируем регулярные выражения для производительности
        self.patterns_to_remove: List[Pattern] = [
            re.compile(r'\(\s*пусто\s*\)', re.IGNORECASE),
            re.compile(r'\(\s*или\s+аналог\s*\)', re.IGNORECASE)
        ]
        self.find_all_parentheses_re: Pattern = re.compile(r'\(.*?\)')
        self.whitespace_re: Pattern = re.compile(r'\s+')
        # ИЗМЕНЕНО: Убран IGNORECASE, т.к. нормализация регистра происходит позже и отдельно.
        self.multiplication_re: Pattern = re.compile(r'(\d)\s*X\s*(\d)')

    def normalize(self, article: str) -> str:
        """
        Применяет полную последовательность очистки к одной строке артикула.

        Args:
            article (str): Входная строка артикула.

        Returns:
            str: Нормализованная строка артикула.
        """
        if not isinstance(article, str):
            return ""
            
        norm_article = self._normalize_whitespace_and_newlines(article)
        norm_article = self._clean_parentheses_content(norm_article)
        norm_article = self._standardize_separators(norm_article)
        norm_article = self._map_cyrillic_to_latin(norm_article)
        norm_article = self._insert_hyphen_between_letter_digit(norm_article)
        norm_article = self._standardize_special_chars(norm_article)
        norm_article = self._convert_to_uppercase(norm_article) # Сначала в ВЕРХНИЙ регистр
        norm_article = self._normalize_multiplication_sign(norm_article) # Потом убираем пробелы у 'X'
        norm_article = self._normalize_whitespace_and_newlines(norm_article)
        
        return norm_article

    def _normalize_whitespace_and_newlines(self, text: str) -> str:
        text = text.replace('\n', ' ')
        return self.whitespace_re.sub(' ', text).strip()

    def _clean_parentheses_content(self, text: str) -> str:
        cleaned_text = text
        for pattern in self.patterns_to_remove:
            cleaned_text = pattern.sub('', cleaned_text)
        
        if self.logger:
            remaining = self.find_all_parentheses_re.findall(cleaned_text)
            if remaining:
                # ИЗМЕНЕНО: Упрощен вызов логгера для совместимости
                self.logger.warning(f"В артикуле '{text}' после чистки остались скобки: {remaining}")
        return cleaned_text

    def _standardize_separators(self, text: str) -> str:
        return text.replace(',', '.')

    def _map_cyrillic_to_latin(self, text: str) -> str:
        for cyr, lat in self.cyrillic_map.items():
            text = text.replace(cyr, lat)
        return text

    def _normalize_multiplication_sign(self, text: str) -> str:
        return self.multiplication_re.sub(r'\1X\2', text)

    def _convert_to_uppercase(self, text: str) -> str:
        return text.upper()
    
    def _insert_hyphen_between_letter_digit(self, text: str) -> str: ## ДОБАВЛЕНО (новый метод)
        """Вставляет дефис между буквами и цифрами, и наоборот."""
        # Вставка дефиса после буквы, перед цифрой (e.g., "BSI1000" -> "BSI-1000")
        text = re.sub(r'([A-Za-zА-Яа-я])(\d)', r'\1-\2', text)
        # Вставка дефиса после цифры, перед буквой (e.g., "100S" -> "100-S")
        text = re.sub(r'(\d)([A-Za-zА-Яа-я])', r'\1-\2', text)
        return text

    def _standardize_special_chars(self, text: str) -> str:
        """Заменяет '/' и пробелы на '-'."""
        text = text.replace('/', '-')
        text = text.replace(' ', '-')
        text = re.sub(r'-+', '-', text)
        return text