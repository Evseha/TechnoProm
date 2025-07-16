# final_model.py - Класс для формирования финального вывода пайплайна

import asyncio
import os
import json
import pandas as pd
import sys

from config import AppConfig
from app_logger import AppLogger
from gemini_simple_text_processor import GeminiSimpleTextProcessor


class FinalModel:
    """
    Класс для формирования финального вывода пайплайна,
    используя результаты предыдущих шагов и собственные инструкции
    модели Gemini.
    """
    def __init__(self, logger: AppLogger):
        self.config = AppConfig()
        self.logger = logger

        # Путь к файлу с инструкциями для этой модели
        self.instructions_file = 'instructions_model_3.txt'

        # Инициализация GeminiSimpleTextProcessor
        self.gemini_processor = GeminiSimpleTextProcessor(
            api_key_env_var=self.config.GEMINI_API_KEY_ENV_VAR,
            instructions_file=self.instructions_file,
            model_name=self.config.GEMINI_MODEL_NAME,
            generation_config=self.config.GEMINI_GENERATION_CONFIG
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
            f"Сформируй конечный, агрегированный вывод, учитывая все предоставленные данные и инструкции из '{self.instructions_file}'. "
            f"Ответ должен быть в формате JSON.\n"
            f"ВАЖНО: Ответ должен быть ТОЛЬКО ОДНИМ валидным JSON-объектом или ОДНИМ валидным JSON-массивом, без лишнего текста до или после него." # Обновлено для модели
        )

        try:
            self.logger.info(f"Отправляем запрос в Gemini для формирования финального вывода. Длина промпта: {len(full_prompt)} символов.")
            final_output_raw = await self.gemini_processor.process_text_prompt(full_prompt, self.logger)

            if final_output_raw:
                try:
                    # Попытка найти и распарсить первый валидный JSON-объект или массив в строке
                    # Эта логика пытается найти начало первого JSON-объекта или массива и
                    # соответствующий ему конец, игнорируя лишние символы до или после.
                    
                    clean_response = final_output_raw.strip()
                    
                    # Find the first '{' or '['
                    json_start = -1
                    for i, char in enumerate(clean_response):
                        if char == '{' or char == '[':
                            json_start = i
                            break
                    
                    if json_start == -1:
                        self.logger.error(f"Не удалось найти начало JSON-объекта или массива в ответе Gemini. Сырой ответ: {clean_response[:500]}...")
                        return {"error": "No JSON start found in Gemini response", "raw_response": clean_response}

                    # Find the corresponding '}' or ']'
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
                            else: # Mismatched closing brace
                                self.logger.warning(f"Несоответствующая закрывающая скобка '}}' найдена в ответе. Попытка восстановить JSON. Position: {i}")
                                # Try to continue to find a full JSON block
                                pass
                        elif char == ']':
                            if stack and stack[-1] == '[':
                                stack.pop()
                            else: # Mismatched closing bracket
                                self.logger.warning(f"Несоответствующая закрывающая скобка ']' найдена в ответе. Попытка восстановить JSON. Position: {i}")
                                # Try to continue to find a full JSON block
                                pass
                        
                        if not stack: # Stack is empty, means a complete JSON block is found
                            json_end = i
                            break
                    
                    if json_end == -1:
                        self.logger.error(f"Не удалось найти соответствующую закрывающую скобку для JSON-объекта/массива в ответе Gemini. Сырой ответ: {clean_response[:500]}...")
                        return {"error": "Incomplete JSON object/array in Gemini response", "raw_response": clean_response}
                    
                    json_string = clean_response[json_start : json_end + 1]
                    final_output_json = json.loads(json_string)
                    self.logger.info("Финальный вывод успешно сформирован и декодирован из JSON.")
                    return final_output_json

                except json.JSONDecodeError as e:
                    self.logger.error(f"Ошибка декодирования JSON из ответа Gemini для финального вывода: {e}. Сырой ответ: {final_output_raw[:500]}...")
                    return {"error": "JSON decoding error in final output", "raw_response": final_output_raw}
            else:
                self.logger.warning("Gemini не вернул данных для финального вывода.")
                return {"status": "No final output generated by Gemini."}

        except Exception as e:
            self.logger.error(f"Ошибка при вызове Gemini для формирования финального вывода: {e}")
            return {"error": f"API call error for final output: {e}"}