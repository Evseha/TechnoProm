# src/initial_handler_.py

import json
import pandas as pd
from typing import Dict, Tuple, List, Optional
from .config_ import AppConfig
from .app_logger_ import AppLogger
from .article_normalizer import ArticleNormalizer
from .string_matcher import StringMatcher

class InitialHandler:
    """
    Выполняет "быстрый" пакетный поиск точных совпадений артикулов конкурентов
    с артикулами OSTEC по заранее подготовленной таблице сопоставлений.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: Dict, normalizer: ArticleNormalizer, matcher: StringMatcher):
        self.config = config
        self.logger = logger
        self.matching_df = db['matching_df']
        self.art_concurent_col = config.ART_CONCURENT_COL
        self.art_ostec_col = config.ART_OSTEC_COL
        self.name_ostec_col = config.NAME_OSTEC_COL
        self.normalizer = normalizer
        self.matcher = matcher

    def check_similarity(self, dirty_positions: list[dict]) -> Tuple[list, list]:
        """
        Выполняет "быстрый" поиск по таблице сопоставлений для пакета позиций.

        Args:
            dirty_positions (list[dict]): Список словарей, представляющих "грязные"
                                          позиции, извлеченные из файла.

        Returns:
            Tuple[list, list]: Кортеж из двух списков:
                1.  final_results: Список с найденными совпадениями (dict)
                    или None, если совпадение не найдено.
                совпадения в словаре по полям:
                    "артикул товара"
                    "наименование товара"
                    "количество"
                    "ед. измерения"
                2.  unprocessed_for_llm: Список с исходными позициями (dict),
                    для которых не нашлось совпадений, или None.
        """
        self.logger.info(f"InitialHandler: начало быстрого поиска для {len(dirty_positions)} позиций.")

        final_results: List[Optional[dict]] = [None] * len(dirty_positions)
        unprocessed_for_llm: List[Optional[dict]] = [None] * len(dirty_positions)

        # Создаем множество (set) из всех артикулов конкурентов для ОЧЕНЬ быстрого поиска
        matching_partnumbers = set(self.matching_df[self.art_concurent_col].dropna().unique())

        for i, position in enumerate(dirty_positions):
            # Используем .get() для безопасного извлечения, на случай если ключа 'код' нет
            original_partnumber = position.get('код') # ИЗМЕНЕНО: Сохраняем исходный артикул
            units = position.get('ед_изм')
            quantity = position.get('количество')

            self.logger.info(f"InitialHandler: Извлечены артикул: {original_partnumber}, в кол-ве {quantity} {units} (ед. изм.).")

            # Нормализуем входящий артикул перед поиском
            if original_partnumber:
                normalized_partnumber, _ = self.normalizer.normalize(original_partnumber)
                self.logger.info(f"Нормализованный артикул: {normalized_partnumber}")
                matched_partnumber = self.matcher.match_strings(normalized_partnumber, matching_partnumbers)
            else:
                normalized_partnumber = None
                matched_partnumber = None

            # Проверяем, есть ли артикул и находится ли он в нашем множестве артикулов

            if normalized_partnumber and normalized_partnumber in matching_partnumbers:
                self.logger.info(f"Найдено прямое вхождение артикула: {normalized_partnumber} во множество артикулов конкурента.")

                # ВЕТКА: СОВПАДЕНИЕ НАЙДЕНО. Находим соответствующую строку в DataFrame.
                match_row = self.matching_df.loc[self.matching_df[self.art_concurent_col] == normalized_partnumber]                
                
                # Формируем результат в виде словаря
                found_product = {
                    "артикул товара": match_row[self.art_ostec_col].iloc[0],
                    "наименование товара": match_row[self.name_ostec_col].iloc[0],
                    "количество": quantity,
                    "единицы измерения": units
                }
                # Логируем, что именно было найдено. ## ДОБАВЛЕНО
                self.logger.info(f"InitialHandler. {i}. Найдено прямое совпадение: '{original_partnumber}' -> (норм: '{normalized_partnumber}') -> OSTEC: '{found_product['артикул товара']}'")

                final_results[i] = found_product
                unprocessed_for_llm[i] = None            ## ДОБАВЛЕНО: Явно указываем, что для LLM этой позиции нет
            elif normalized_partnumber and matched_partnumber:
                self.logger.info(f"Проверяем примерное сопоставление артикула: {normalized_partnumber} со артикулом конкурента.")
                # ВЕТКА: ПРИБЛИЗИТЕЛЬНОЕ СОВПАДЕНИЕ НАЙДЕНО. Находим соответствующую строку в DataFrame.
                match_row = self.matching_df.loc[self.matching_df[self.art_concurent_col] == matched_partnumber]                
                
                # Формируем результат в виде словаря
                found_product = {
                    "артикул товара": match_row[self.art_ostec_col].iloc[0],
                    "наименование товара": match_row[self.name_ostec_col].iloc[0],
                    "количество": quantity,
                    "единицы измерения": units
                }
                # Логируем, что именно было найдено. ## ДОБАВЛЕНО
                self.logger.info(f"StringMatcher. {i}. Найдено приблизительное совпадение: '{original_partnumber}' -> (норм: '{matched_partnumber}') -> OSTEC: '{found_product['артикул товара']}'")

                final_results[i] = found_product
                unprocessed_for_llm[i] = None            ## ДОБАВЛЕНО: Явно указываем, что для LLM этой позиции нет

            else:
                # ВЕТКА: СОВПАДЕНИЕ НЕ НАЙДЕНО
                unprocessed_for_llm[i] = position
                self.logger.info(f"InitialHandler. {i}. Не найдено прямое совпадение для артикула: '{original_partnumber}'")
        
        found_count = unprocessed_for_llm.count(None)
        self.logger.info(f"InitialHandler: найдено {found_count} прямых совпадений.")

        return final_results, unprocessed_for_llm
        