# gemini_simple_text_processor.py

import google.generativeai as genai
import os
from dotenv import load_dotenv
import asyncio

class GeminiSimpleTextProcessor:
    """
    Процессор текста для взаимодействия с моделью Gemini,
    предназначенный для обработки одиночных текстовых запросов
    и получения чистого текстового ответа.
    """
    def __init__(self,
                 api_key_env_var: str,
                 ### instructions_file: str,
                 model_name: str,
                 generation_config: dict):
        self.api_key_env_var = api_key_env_var
        ### self.instructions_file = instructions_file
        self.model_name = model_name
        self.generation_config = generation_config if generation_config is not None else {}

        self._configure_api()

    def _configure_api(self):
        """
        Настраивает API-ключ Gemini и инициализирует модель.
        """
        load_dotenv() # Загружаем переменные окружения из .env файла
        api_key = os.getenv(self.api_key_env_var)
        if not api_key:
            raise ValueError(f"API ключ Gemini не найден в переменной окружения: {self.api_key_env_var}")

        genai.configure(api_key=api_key)
        self.model = genai.GenerativeModel(self.model_name)

    async def process_text_prompt(self, text_prompt: str, instructions: str, logger) -> str:
        """
        Отправляет текстовый промпт модели Gemini и возвращает очищенный строковый результат.

        Args:
            text_prompt (str): Входной текст для обработки (например, описание товара).
            instructions (str): Готовый текст инструкций для модели.
            logger: Объект логгера для записи сообщений.

        Returns:
            str: Очищенный ответ от модели (тип товара) или пустая строка в случае ошибки.
        """
        try:
            # Инструкции для модели

###            if not os.path.exists(self.instructions_file):
###                logger.error(f"Файл инструкций '{self.instructions_file}' не найден.")
###                return ""
###
###            with open(self.instructions_file, 'r', encoding='utf-8') as f:
###                instructions = f.read()

            # Создаем историю чата: сначала инструкции, затем пользовательский промпт
            # Включаем инструкции прямо в промпт.
            full_prompt = f"{instructions}\n\nInput: {text_prompt}\nOutput:"

            # Отправляем запрос модели
            response = await self.model.generate_content_async(
                contents=full_prompt,
                generation_config=self.generation_config
            )

            model_output_raw = response.text

            # Очистка ответа модели: удаляем ```json и ```
            model_output = model_output_raw.strip()
            
            # Удаляем маркеры JSON, если модель ошибочно их вернула
            if model_output.startswith("```json"):
                model_output = model_output[len("```json"):].lstrip()
            if model_output.endswith("```"):
                model_output = model_output[:-len("```")].rstrip()

            # ИСПРАВЛЕНИЕ: Удалена логика удаления внешних [] скобок.
            # Теперь, если модель возвращает JSON-массив, он останется массивом.
            # final_model.py будет отвечать за корректный парсинг.

            return model_output.strip()

        except genai.types.BlockedPromptException as e:
            logger.error(f"Промпт был заблокирован из-за нарушения политики безопасности: {e}")
            return ""
        except genai.types.BrokenResponseException as e:
            logger.error(f"Модель вернула некорректный ответ: {e}. Возможно, параметры 'stop_sequences' были слишком агрессивными.")
            return ""
        except Exception as e:
            logger.error(f"Ошибка при обращении к Gemini API: {e}")
            return ""