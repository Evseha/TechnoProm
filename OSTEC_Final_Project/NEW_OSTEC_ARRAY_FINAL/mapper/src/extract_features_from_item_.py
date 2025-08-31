# src/extract_features_from_item_.py - [АГЕНТ 2] Класс для извлечения характеристик товара из текстовых данных

import asyncio
import os
import json
import sys
import time # Для задержки между попытками

from .config_ import AppConfig
from .app_logger_ import AppLogger
from .gemini_simple_text_processor_ import GeminiSimpleTextProcessor


class FeatureExtractionError(Exception):
    """Кастомное исключение для ошибок при извлечении характеристик."""
    pass

class ItemFeatureExtractor:
    """
    Класс для извлечения характеристик товара из текстовых данных
    с использованием Gemini API и динамического списка характеристик,
    включающий валидацию ответа и повторные попытки.
    Предназначен для использования в качестве подключаемого сервиса.
    """
#    MAX_RETRIES = 5  # Максимальное количество попыток запроса к модели
#    RETRY_DELAY_SECONDS = 30  # Задержка в секундах между попытками

    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger
        self.db = db

        # Получаем готовый текст инструкции из db ## ИЗМЕНЕНО
        # self.instructions_text = db['instruction_2'] ## ИЗМЕНЕНО

        # Путь к файлу с инструкциями для модели
        #self.instructions_file = 'instructions_model_2.txt'

        # Параметры повторных попыток
        self.MAX_RETRIES = self.config.MAX_BATCH_RETRIES # Используем MAX_BATCH_RETRIES из конфига
        self.RETRY_DELAY_SECONDS = self.config.BATCH_RETRY_DELAY_SECONDS # Используем BATCH_RETRY_DELAY_SECONDS из конфига
        
        # Инициализация GeminiSimpleTextProcessor
        self.gemini_processor = GeminiSimpleTextProcessor(
            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
            instructions_file=self.db['instruction_2'],
            model_name=self.config.GEMINI_MODEL_NAME,
            generation_config=self.config.GEMINI_GENERATION_CONFIG,
            rate_limit_calls=self.config.GEMINI_RATE_LIMIT_CALLS, ## ИЗМЕНЕНО
            rate_limit_period=self.config.GEMINI_RATE_LIMIT_PERIOD_SECONDS ## ИЗМЕНЕНО
            #max_concurrent_requests=self.config.MAX_CONCURRENT_GEMINI_REQUESTS ## ИЗМЕНЕНО
        )

    async def _validate_extracted_keys(self, extracted_dict: dict, expected_features: list[str]) -> bool:
        """
        Проверяет, что ключи в извлеченном словаре точно совпадают с ожидаемыми характеристиками.
        Возвращает True, если совпадают, иначе False и логирует различия.
        """
        expected_set = set(expected_features)
        extracted_keys_set = set(extracted_dict.keys())

        if expected_set == extracted_keys_set:
            return True
        else:
            missing_keys = expected_set - extracted_keys_set
            extra_keys = extracted_keys_set - expected_set

            if missing_keys:
                self.logger.warning(f"В ответе модели отсутствуют ожидаемые характеристики: {missing_keys}")
            if extra_keys:
                self.logger.warning(f"В ответе модели присутствуют лишние характеристики: {extra_keys}")
            return False

    async def extract_features(self, input_text: str, list_of_features: list[str]) -> dict:
        """
        Извлекает характеристики из предоставленного текста товара, используя заданный список характеристик.
        Включает механизм повторных попыток и валидацию ответа.
        Возвращает словарь с извлеченными характеристиками или информацией об ошибке.
        """
        
        extracted_data = {} # Словарь для хранения извлеченных характеристик

        if not list_of_features:
            self.logger.warning("Получен пустой список характеристик для извлечения. Возвращаем пустой результат.")
            return {}
            # raise FeatureExtractionError("List of features is empty")

        # Формируем динамический промпт для Gemini
        features_str = ', '.join([f'"{f}"' for f in list_of_features])
###        dynamic_prompt = (
###            f"Извлеки следующие характеристики из предоставленного текста. "
###            f"Ответ должен быть строго в формате JSON, где ключи - это названия характеристик, "
###            f"а значения - их извлеченные данные. Если характеристика не найдена в тексте, "
###            f"укажи ее значение как `null`. "
###            f"Характеристики для извлечения: [{features_str}]."
###            f"\n\nТекст для анализа:\n{input_text}"
###        )
        dynamic_prompt = (
            f"Извлеки следующие характеристики из предоставленного текста. "
            f"Ответ должен быть строго в формате JSON, где ключи - это названия характеристик, "
            f"а значения - их извлеченные данные. Если характеристика не найдена в тексте, "
            f"укажи ее значение как `null`. "
            f"Характеристики для извлечения: [{features_str}]."
            f"\n\nТекст для анализа:\n\"{input_text}\""
        )

        success = False
        for retry_attempt in range(self.MAX_RETRIES):
            self.logger.info(f"Попытка API-запроса для извлечения характеристик {retry_attempt + 1}/{self.MAX_RETRIES}...")
            
            try:
                agent = "======================== Агент 2 =========================="
                gemini_response_raw = await self.gemini_processor.process_text_prompt(agent, dynamic_prompt, self.logger)
                
                if gemini_response_raw:
                    try:
                        current_extracted_data = json.loads(gemini_response_raw)
                        
                        if await self._validate_extracted_keys(current_extracted_data, list_of_features):
                            self.logger.info("Успешно извлечены характеристики и проверены ключи.")
                            extracted_data = current_extracted_data
                            success = True
                            break # Выход из цикла, если все успешно
                        else:
                            self.logger.warning("Несоответствие ключей в ответе модели. Повторная попытка...")
                            if retry_attempt < self.MAX_RETRIES - 1:
                                await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                            # else: last attempt, error will be set below
                                
                    except json.JSONDecodeError as e:
                        self.logger.error(f"Ошибка парсинга JSON ответа Gemini: {e}. Сырой ответ: {gemini_response_raw}. Повторная попытка...")
                        if retry_attempt < self.MAX_RETRIES - 1:
                            await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                    except Exception as e:
                        self.logger.error(f"Непредвиденная ошибка при обработке ответа Gemini: {e}. Сырой ответ: {gemini_response_raw}. Повторная попытка...")
                        if retry_attempt < self.MAX_RETRIES - 1:
                            await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                else:
                    self.logger.warning("Gemini не вернул данных. Повторная попытка...")
                    if retry_attempt < self.MAX_RETRIES - 1:
                        await asyncio.sleep(self.RETRY_DELAY_SECONDS)

            except Exception as e: # Ошибка на уровне вызова API (например, проблемы с сетью)
                self.logger.error(f"Ошибка при вызове API Gemini: {e}. Повторная попытка...")
                # Добавляем логику переинициализации при сетевых ошибках
                if isinstance(e, ConnectionError): # Пример для сетевых ошибок
                    self.logger.warning("Обнаружена сетевая ошибка. Переинициализируем процессор Gemini для следующей попытки.")
                    self.gemini_processor = GeminiSimpleTextProcessor(
                        api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
                        instructions_file=self.db['instruction_2'],
                        model_name=self.config.GEMINI_MODEL_NAME,
                        generation_config=self.config.GEMINI_GENERATION_CONFIG,
                        rate_limit_calls=self.config.GEMINI_RATE_LIMIT_CALLS, ## ИЗМЕНЕНО
                        rate_limit_period=self.config.GEMINI_RATE_LIMIT_PERIOD_SECONDS ## ИЗМЕНЕНО

                    )
                if retry_attempt < self.MAX_RETRIES - 1:
                    await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                else:
                    self.logger.error(f"Все {self.MAX_RETRIES} попыток извлечения характеристик завершились неудачей из-за ошибки API.")
                    raise FeatureExtractionError(f"API call failed after max retries: {e}")

        if not success: # Если после всех попыток успех не достигнут
            self.logger.error("Извлечение характеристик не удалось после всех попыток. Проверьте логи.")
            raise FeatureExtractionError("Feature extraction failed after all retries.")
            
        return extracted_data # Этот return сработает только если success == True