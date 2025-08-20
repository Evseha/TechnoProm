# src/article_normalizer.py
import re
from typing import List, Optional, Pattern
from .config_ import AppConfig
from .app_logger_ import AppLogger

class ArticleNormalizer:
    """
    Сервис для очистки и нормализации строки артикула.
    Инкапсулирует все шаги по приведению артикула к единому стандарту.
    Не зависит от pandas, работает с обычными строками.
    """
    def __init__(self, config: AppConfig, logger: AppLogger):
        self.config = config
        self.logger = logger
        self.cyrillic_map: dict[str, str] = self.config.CYRILLIC_TO_LATIN_MAP
        
        # Предкомпилируем регулярные выражения для производительности
        self.patterns_to_remove: List[Pattern] = [
            re.compile(r'\(\s*пусто\s*\)', re.IGNORECASE),
            re.compile(r'\(?\s*или\s+аналог\s*\)?', re.IGNORECASE)
        ]
        self.find_all_parentheses_re: Pattern = re.compile(r'\(.*?\)')
        self.whitespace_re: Pattern = re.compile(r'\s+')
        # ИЗМЕНЕНО: Убран IGNORECASE, т.к. нормализация регистра происходит позже и отдельно.
        self.multiplication_re: Pattern = re.compile(r'(\d)\s*X\s*(\d)')

    def normalize(self, article: str) -> tuple[str, list[str]]:
        """
        Применяет полную последовательность очистки к одной строке артикула.

        Args:
            article (str): Входная строка артикула.

        Returns:
            tuple[str, list[str]]: Кортеж из (нормализованная строка, список изменений).
        """
        if not isinstance(article, str):
            return "", []
        
        original_article = article
        changes = set()
        
        norm_article, changed = self._normalize_whitespace_and_newlines(original_article)
        if changed: changes.add("Нормализация пробелов")

        norm_article, changed = self._clean_parentheses_content(norm_article)
        if changed: changes.add("Удалено содержимое в скобках")

        norm_article, changed = self._standardize_separators(norm_article)
        if changed: changes.add("Замена ',' на '.'")

        norm_article, changed = self._map_cyrillic_to_latin(norm_article)
        if changed: changes.add("Транслитерация кириллицы")

        norm_article, changed = self._insert_hyphen_between_letter_digit(norm_article)
        if changed: changes.add("Вставка '-' между буквами и цифрами")

        norm_article, changed = self._standardize_special_chars(norm_article)
        if changed: changes.add("Стандартизация разделителей на '-'")
        
        norm_article, changed = self._convert_to_uppercase(norm_article) # Сначала в ВЕРХНИЙ регистр
        if changed: changes.add("Приведение к верхнему регистру")

        norm_article, changed = self._normalize_multiplication_sign(norm_article) # Потом убираем пробелы у 'X'
        if changed: changes.add("Нормализация знака умножения 'X'")

        norm_article, changed_again = self._normalize_whitespace_and_newlines(norm_article)
        if changed_again and "Нормализация пробелов" not in changes:
            changes.add("Нормализация пробелов")
        
        return norm_article, sorted(list(changes))
        
    def _normalize_whitespace_and_newlines(self, text: str) -> tuple[str, bool]:
        original_text = text
        text = text.replace('\n', ' ')
        processed_text = self.whitespace_re.sub(' ', text).strip()
        return processed_text, processed_text != original_text.strip()

    def _clean_parentheses_content(self, text: str) -> tuple[str, bool]:
        original_text = text
        cleaned_text = text
        for pattern in self.patterns_to_remove:
            cleaned_text = pattern.sub('', cleaned_text)
        
        if self.logger:
            remaining = self.find_all_parentheses_re.findall(cleaned_text)
            if remaining:
                self.logger.warning(f"В артикуле '{text}' после чистки остались скобки: {remaining}")
        return cleaned_text, cleaned_text != original_text

    def _standardize_separators(self, text: str) -> tuple[str, bool]:
        processed_text = text.replace(',', '.')
        return processed_text, ',' in text

    def _map_cyrillic_to_latin(self, text: str) -> tuple[str, bool]:
        original_text = text
        for cyr, lat in self.cyrillic_map.items():
            text = text.replace(cyr, lat)
        return text, text != original_text

    def _normalize_multiplication_sign(self, text: str) -> tuple[str, bool]:
        processed_text = self.multiplication_re.sub(r'\1X\2', text)
        return processed_text, processed_text != text
    
    def _convert_to_uppercase(self, text: str) -> tuple[str, bool]:
        processed_text = text.upper()
        return processed_text, processed_text != text
    
    def _insert_hyphen_between_letter_digit(self, text: str) -> tuple[str, bool]:
        """Вставляет дефис между буквами и цифрами, и наоборот."""
        original_text = text
        # Вставка дефиса после буквы, перед цифрой (e.g., "BSI1000" -> "BSI-1000")
        text = re.sub(r'([A-Za-zА-Яа-я])(\d)', r'\1-\2', text)
        # Вставка дефиса после цифры, перед буквой (e.g., "100S" -> "100-S")
        text = re.sub(r'(\d)([A-Za-zА-Яа-я])', r'\1-\2', text)
        return text, text != original_text
    
    def _standardize_special_chars(self, text: str) -> tuple[str, bool]:
        """Заменяет '/' и пробелы на '-', а также удаляет пограничные дефисы."""
        original_text = text
        text = text.replace('/', '-')
        text = text.replace(' ', '-')
        text = re.sub(r'-+', '-', text)
        text = text.strip('-')
        return text, text != original_text