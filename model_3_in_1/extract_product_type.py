# extract_product_type.py - Класс для извлечения типа товара из входной текстовой строки

import asyncio
import os
import sys

from config import AppConfig
from app_logger import AppLogger
from gemini_simple_text_processor import GeminiSimpleTextProcessor


class ProductTypeExtractor:
    """
    Класс для извлечения типа товара из входной текстовой строки
    с использованием модели Gemini через GeminiSimpleTextProcessor.
    Предназначен для использования в качестве подключаемого сервиса.
    """
    def __init__(self, logger: AppLogger):
        self.config = AppConfig()
        self.logger = logger # Получаем логгер из оркестратора

        # Определяем путь к файлу с инструкциями
        self.instructions_file = 'instructions_model_1.txt' 

        # Инициализация GeminiSimpleTextProcessor
        self.gemini_processor = GeminiSimpleTextProcessor(
            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
            instructions_file=self.instructions_file,
            model_name=self.config.GEMINI_MODEL_NAME,
            generation_config=self.config.GEMINI_GENERATION_CONFIG
        )

    async def extract_type(self, input_text: str) -> str:
        """
        Извлекает тип товара из предоставленной текстовой строки.
        Возвращает извлеченный тип товара или значение по умолчанию.
        """
        self.logger.info("Начинаем извлечение типа товара из текста.")
        product_type_default = "Неизвестный тип товара" # Значение по умолчанию

        if not input_text:
            self.logger.warning("Получен пустой текст для извлечения типа товара.")
            return product_type_default

        try:
            self.logger.info(f"Обрабатываемый текст для типа: '{input_text[:100]}...'")

            # Вызываем метод process_text_prompt из GeminiSimpleTextProcessor
            final_product_type = await self.gemini_processor.process_text_prompt(input_text, self.logger)

            if final_product_type:
                self.logger.info(f"Извлеченный тип товара: '{final_product_type}'.")
                return final_product_type
            else:
                self.logger.warning("Gemini не вернул тип товара. Возвращаем значение по умолчанию.")
                return product_type_default

        except Exception as e:
            self.logger.error(f"Произошла ошибка при извлечении типа товара: {e}")
            return product_type_default