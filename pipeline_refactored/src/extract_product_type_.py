# src/extract_product_type_.py - [АГЕНТ 1] Класс для извлечения типа товара из входной текстовой строки

import asyncio
import os
import sys

# Импорт необходимых классов
from .config_ import AppConfig
from .app_logger_ import AppLogger
from .gemini_simple_text_processor_ import GeminiSimpleTextProcessor

class ProductTypeExtractor:
    """
    Класс для извлечения типа товара из входной текстовой строки
    с использованием модели Gemini через GeminiSimpleTextProcessor.
    Предназначен для использования в качестве подключаемого сервиса.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger    
        self.db = db

        # Получаем готовый текст инструкции из db ## ИЗМЕНЕНО
        #self.instructions_text = db['instruction_1'] ## ИЗМЕНЕНО
        
        # Определяем путь к файлу с инструкциями
        #self.instructions_file = db['instruction_1'],

        # Параметры повторных попыток
        self.MAX_RETRIES = self.config.MAX_BATCH_RETRIES # Используем MAX_BATCH_RETRIES из конфига
        self.RETRY_DELAY_SECONDS = self.config.BATCH_RETRY_DELAY_SECONDS # Используем BATCH_RETRY_DELAY_SECONDS из конфига

        # Инициализация GeminiSimpleTextProcessor
        self.gemini_processor = GeminiSimpleTextProcessor(
            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
            instructions_file=self.db['instruction_1'],
            model_name=self.config.GEMINI_MODEL_NAME,
            generation_config=self.config.GEMINI_GENERATION_CONFIG,
            rate_limit_calls=self.config.GEMINI_RATE_LIMIT_CALLS, ## ИЗМЕНЕНО
            rate_limit_period=self.config.GEMINI_RATE_LIMIT_PERIOD_SECONDS ## ИЗМЕНЕНО
            #max_concurrent_requests=self.config.MAX_CONCURRENT_GEMINI_REQUESTS ## ИЗМЕНЕНО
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

        success = False
        final_product_type = ""

        for retry_attempt in range(self.MAX_RETRIES):
            try:
                self.logger.info(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Обрабатываемый текст для типа: '{input_text[:100]}...'")

                # Вызываем метод process_text_prompt из GeminiSimpleTextProcessor
                
                agent = "======================== Агент 1 =========================="
                current_product_type = await self.gemini_processor.process_text_prompt(agent, input_text, self.logger)

                if current_product_type:
                    final_product_type = current_product_type
                    success = True
                    self.logger.info(f"Извлеченный тип товара: '{final_product_type}'.")
                    break # Выход из цикла, если успешно

                else:
                    self.logger.warning(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Gemini не вернул тип товара.")
                    if retry_attempt < self.MAX_RETRIES - 1:
                        self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                        await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                    else:
                        self.logger.error(f"Все {self.MAX_RETRIES} попыток извлечения типа товара завершились неудачей.")
                        
            except Exception as e:
                self.logger.error(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Ошибка при вызове Gemini для извлечения типа товара: {e}")
                # Добавляем логику переинициализации при сетевых ошибках
                if isinstance(e, ConnectionError): # Пример для сетевых ошибок
                    self.logger.warning("Обнаружена сетевая ошибка. Переинициализируем процессор Gemini для следующей попытки.")
                    self.gemini_processor = GeminiSimpleTextProcessor(
                        api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
                        instructions_file=self.db['instruction_1'],
                        model_name=self.config.GEMINI_MODEL_NAME,
                        generation_config=self.config.GEMINI_GENERATION_CONFIG
                    )
                if retry_attempt < self.MAX_RETRIES - 1:
                    self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                    await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                else:
                    self.logger.critical(f"Все {self.MAX_RETRIES} попыток извлечения типа товара завершились неудачей из-за ошибки.")
            
        if not success:
            self.logger.warning("Извлечение типа товара не удалось после всех попыток. Возвращаем значение по умолчанию.")
            return product_type_default
        else:
            return final_product_type