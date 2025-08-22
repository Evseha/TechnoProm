# src/ner_article_extractor.py

import spacy
from typing import List, Optional, Dict
from .config_ import AppConfig
from .app_logger_ import AppLogger

class NerArticleExtractor():
    """
    Сервис для извлечения и коррекции артикулов с помощью NER-модели.
    Обогащает "сырые" данные, добавляя в них ключ 'код' с найденным артикулом.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: Dict) -> None:
        """
        Инициализирует экстрактор, получая готовую NER-модель из `db`.
        """
        self.config = config
        self.logger = logger
        self.nlp_model = db['ner_model']
        # self.logger.info("NerArticleExtractor инициализирован с загруженной моделью.")

    def _extract_raw_article(self, text: str) -> Optional[str]:
        """
        Выполняет поиск "сырого" артикула в строке с помощью NER-модели.
        """

        if not text or not text.strip():
            return None

        # Обрабатываем текст моделью
        doc = self.nlp_model(text)
        
        # Ищем все сущности с меткой ARTICLE
        candidates = [ent.text.strip() for ent in doc.ents if ent.label_ == "ARTICLE"]
        
        if candidates:
            # Берем первого кандидата как наиболее вероятного
            raw_article = candidates[0]
            self.logger.info(f"NER нашла кандидата в артикулы: '{raw_article}'")
            return raw_article
        
        return None

    def _correct_partial_article(self, raw_article: str, original_text: str) -> str:
        """
        Корректирует неполный артикул, находя его полное вхождение в тексте.
        """
        # Разбиваем исходный текст на "слова" по пробелам.
        # Это простой, но часто эффективный способ.
        words = original_text.split()
        
        for word in words:
            # Если "сырой" артикул является частью "слова" из текста
            if raw_article in word:
                # И если это "слово" не совпадает с самим артикулом (т.е. мы нашли более длинное слово)
                if word != raw_article:
                    self.logger.info(f"Артикул '{raw_article}' скорректирован до полного слова: '{word}'")
                    return word # Возвращаем полное "слово"
        
        # Если полного вхождения не найдено, возвращаем то, что нашли изначально
        return raw_article
    
    def enrich_positions(self, positions: list[dict]) -> list[dict]:
        """
        Основной метод: обогащает список позиций, добавляя ключ 'код' с найденным артикулом.
        """
        self.logger.info(f"NerArticleExtractor: начало обогащения {len(positions)} позиций.")
        enriched_positions = []

        for i, position in enumerate(positions):
            # Создаем копию, чтобы не изменять оригинальный список
            new_position = position.copy()

            # ШАГ 1: Проверяем наличие артикула в приоритетных полях
            existing_article = new_position.get('код') or new_position.get('Артикул') or new_position.get('артикул')
            if existing_article:
                new_position['код'] = existing_article # Гарантируем, что результат будет в поле 'код'
                self.logger.info(f"Позиция {i}: Артикул ('{existing_article}') уже существует. Пропускаем NER.")
                enriched_positions.append(new_position)
                continue # Переходим к следующей позиции

            # ШАГ 2: Если артикул не найден, ищем текст для обработки в приоритетных полях
            text_to_process = position.get("Номенклатура") or position.get("Наименование") or position.get("Название") or position.get("наименование товара") or ""

            if text_to_process:
                # Шаг 1: Извлечь "сырой" артикул
                raw_article = self._extract_raw_article(text_to_process)
                
                if raw_article:
                    # Шаг 2: Скорректировать его, если он частичный
                    corrected_article = self._correct_partial_article(raw_article, text_to_process)
                    
                    # Шаг 3: Записать результат в новый ключ 'код'
                    new_position['код'] = corrected_article
                    self.logger.info(f"Позиция {i}: Найден и добавлен артикул -> '{corrected_article}'")
                else:
                    new_position['код'] = None
                    self.logger.info(f"Позиция {i}: Артикул в тексте не найден.")
            else:
                self.logger.warning(f"Позиция {i}: не найдено поле для поиска 'Номенклатура' (или 'Наименование', или 'Название', или 'наименование товара').")
            
            enriched_positions.append(new_position)
            
        self.logger.info("NerArticleExtractor: обогащение позиций завершено.")
        return enriched_positions