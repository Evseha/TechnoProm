# src/final_model_.py - [АГЕНТ 3] Класс для формирования финального вывода пайплайна

import asyncio
import os
import json
import pandas as pd
import sys

# Импорт необходимых классов
from .config_ import AppConfig
from .app_logger_ import AppLogger
from .gemini_simple_text_processor_ import GeminiSimpleTextProcessor

class FinalModel:
    """
    Класс для формирования финального вывода пайплайна,
    используя результаты предыдущих шагов и собственные инструкции
    модели Gemini.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger
        self.db = db

        # Получаем готовый текст инструкции из db
        #self.instructions_text = db['instruction_3'] ## ИЗМЕНЕНО

        # Путь к файлу с инструкциями для этой модели
        self.instructions_file = 'instructions_model_3.txt'

        # Параметры повторных попыток
        self.MAX_RETRIES = self.config.MAX_BATCH_RETRIES
        self.RETRY_DELAY_SECONDS = self.config.BATCH_RETRY_DELAY_SECONDS

        # Инициализация GeminiSimpleTextProcessor
        self.gemini_processor = GeminiSimpleTextProcessor(
            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
            instructions_file=self.db['instruction_3'],
            model_name=self.config.GEMINI_MODEL_NAME,
            generation_config=self.config.GEMINI_GENERATION_CONFIG,
            rate_limit_calls=self.config.GEMINI_RATE_LIMIT_CALLS, ## ИЗМЕНЕНО
            rate_limit_period=self.config.GEMINI_RATE_LIMIT_PERIOD_SECONDS ## ИЗМЕНЕНО
            #max_concurrent_requests=self.config.MAX_CONCURRENT_GEMINI_REQUESTS ## ИЗМЕНЕНО
        )

    async def generate_final_output(self, extracted_features: dict, filtered_DF: pd.DataFrame) -> dict:
        """
        Формирует окончательный вывод на основе извлеченных характеристик
        и дополнительно отфильтрованных данных.
        """
        self.logger.info("Начинаем формирование финального вывода с помощью Gemini (FinalModel).")

        extracted_features_str = json.dumps(extracted_features, ensure_ascii=False, indent=4)
        filtered_df_str = filtered_DF.to_json(orient='records', indent=4, force_ascii=False)

        full_prompt = (
            f"Используя следующие данные:\n\n"
            f"Извлеченные характеристики товара (extracted_features):\n{extracted_features_str}\n\n"
            f"Отфильтрованные данные (filtered_DF):\n{filtered_df_str}\n\n"
            f"Сформируй ответ в *строгом соответствии* с инструкциями из '{self.instructions_file}'. "
            f"Ответ должен быть в формате JSON.\n"
            f"ВАЖНО: Ответ должен быть ТОЛЬКО ОДНИМ валидным JSON-объектом или ОДНИМ валидным JSON-массивом, без лишнего текста до или после него."
        )

        final_output_json = {}
        success = False

        # ДОБАВЛЯЕМ ЛОГИРОВАНИЕ ПЕРЕД ЦИКЛОМ, ЧТОБЫ ВИДЕТЬ, ЧТО ОТПРАВЛЯЕМ
        self.logger.info(f"--- Промпт для FinalModel (Агент 3) ---")
        self.logger.info(full_prompt)
        self.logger.info(f"--- Конец промпта ---")

        for retry_attempt in range(self.MAX_RETRIES):
            try:
                self.logger.info(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Отправляем запрос в Gemini...")
                # Передаем готовый текст инструкции
                agent = "======================== Агент 1 =========================="
                final_output_raw = await self.gemini_processor.process_text_prompt(agent, full_prompt, self.logger)

                # ДОБАВЛЯЕМ ЛОГИРОВАНИЕ СЫРОГО ОТВЕТА
                self.logger.info(f"--- Сырой ответ от FinalModel (Агент 3) ---")
                self.logger.info(final_output_raw)
                self.logger.info(f"--- Конец сырого ответа ---")

                if final_output_raw:
                    try:
                        clean_response = final_output_raw.strip()
                        
                        json_start = -1
                        for i, char in enumerate(clean_response):
                            if char == '{' or char == '[':
                                json_start = i
                                break
                        
                        if json_start == -1:
                            self.logger.error(f"Не удалось найти начало JSON-объекта или массива в ответе Gemini. Сырой ответ: {clean_response[:500]}...")
                            if retry_attempt < self.MAX_RETRIES - 1:
                                self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                                await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                            continue

                        stack = []
                        json_end = -1
                        for i in range(json_start, len(clean_response)):
                            char = clean_response[i]
                            if char == '{':
                                stack.append('{')
                            elif char == '[':
                                stack.append('[')
                            elif char == '}':
                                if stack and stack[-1] == '{':
                                    stack.pop()
                                else:
                                    pass
                            elif char == ']':
                                if stack and stack[-1] == '[':
                                    stack.pop()
                                else:
                                    pass
                            
                            if not stack:
                                json_end = i
                                break
                        
                        if json_end == -1:
                            self.logger.error(f"Не удалось найти соответствующую закрывающую скобку для JSON-объекта/массива в ответе Gemini. Сырой ответ: {clean_response[:500]}...")
                            if retry_attempt < self.MAX_RETRIES - 1:
                                self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                                await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                            continue
                        
                        json_string = clean_response[json_start : json_end + 1]
                        final_output_json = json.loads(json_string)

                        # ДОБАВЛЯЕМ ЛОГИРОВАНИЕ УСПЕШНОГО РЕЗУЛЬТАТА
                        self.logger.info("--- Успешно распарсенный JSON от FinalModel (Агент 3) ---")
                        # Преобразуем в строку для красивого вывода в лог
                        parsed_json_str = json.dumps(final_output_json, ensure_ascii=False, indent=2)
                        self.logger.info(parsed_json_str)
                        self.logger.info("--- Конец распарсенного JSON ---")

                        self.logger.info("Финальный вывод успешно сформирован и декодирован из JSON.")
                        success = True
                        break

                    except json.JSONDecodeError as e:
                        self.logger.error(f"Ошибка декодирования JSON из ответа Gemini для финального вывода: {e}. Сырой ответ: {final_output_raw[:500]}...")
                        if retry_attempt < self.MAX_RETRIES - 1:
                            self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                            await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                else:
                    self.logger.warning(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Gemini не вернул данных для финального вывода.")
                    if retry_attempt < self.MAX_RETRIES - 1:
                        self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                        await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                    
            except Exception as e:
                self.logger.error(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Ошибка при вызове Gemini...")
                ### self.logger.error(f"Попытка {retry_attempt + 1}/{self.MAX_RETRIES}: Ошибка при вызове Gemini для формирования финального вывода: {e}")
                # Добавляем логику переинициализации при сетевых ошибках
                if isinstance(e, ConnectionError): # Пример для сетевых ошибок
                    self.logger.warning("Обнаружена сетевая ошибка. Переинициализируем процессор Gemini...")                    
                    ### self.logger.warning("Обнаружена сетевая ошибка. Переинициализируем процессор Gemini для следующей попытки.")
                    self.gemini_processor = GeminiSimpleTextProcessor(
                        api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
                        #instructions_file=self.instructions_file,
                        instructions_file=self.db['instruction_3'],
                        model_name=self.config.GEMINI_MODEL_NAME,
                        generation_config=self.config.GEMINI_GENERATION_CONFIG
                    )
                if retry_attempt < self.MAX_RETRIES - 1:
                    self.logger.info(f"Пауза {self.RETRY_DELAY_SECONDS} секунд перед повторной попыткой...")
                    await asyncio.sleep(self.RETRY_DELAY_SECONDS)
                else:
                    self.logger.critical(f"Все {self.MAX_RETRIES} попыток формирования финального вывода завершились неудачей из-за ошибки.")
        
        if not success:
            self.logger.warning("Формирование финального вывода не удалось после всех попыток. Возвращаем ошибку.")
            return {"error": "Failed to generate final output after multiple retries."}
        else:
            return final_output_json