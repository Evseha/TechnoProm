# gemini_simple_text_processor_.py

import google.generativeai as genai
import os
from dotenv import load_dotenv
from google.api_core import exceptions as google_exceptions ## ДОБАВЛЕНО
import asyncio
#from aiolimiter import Limiter ## ДОБАВЛЕНО
from aiolimiter import AsyncLimiter ## ДОБАВЛЕНО

class GeminiSimpleTextProcessor:
    _semaphore = None ## ДОБАВЛЕНО (объявление семафора на уровне класса)
    _limiter = None ## ДОБАВЛЕНО (объявление лимитера на уровне класса)
    """
    Процессор текста для взаимодействия с моделью Gemini,
    предназначенный для обработки одиночных текстовых запросов
    и получения чистого текстового ответа.
    """
    def __init__(self,
                 api_key_env_var: str,
                #instructions_file: str,
                 instructions_file: str,
                 model_name: str,
                 generation_config: dict,
                 rate_limit_calls: int = 10, ## ИЗМЕНЕНО (новый параметр для числа запросов)
                 rate_limit_period: int = 60): ## ИЗМЕНЕНО (новый параметр для периода в секундах)
                #max_concurrent_requests: int = 5): ## ДОБАВЛЕНО (новый параметр)
        self.api_key_env_var = api_key_env_var
        self.instructions = instructions_file
        self.model_name = model_name
        self.generation_config = generation_config if generation_config is not None else {}

        ### if GeminiSimpleTextProcessor._semaphore is None: ## ДОБАВЛЕНО (инициализация семафора, если он еще не создан)
        ###     GeminiSimpleTextProcessor._semaphore = asyncio.Semaphore(max_concurrent_requests) ## ДОБАВЛЕНО

        if GeminiSimpleTextProcessor._limiter is None: ## ДОБАВЛЕНО (инициализация лимитера)
            GeminiSimpleTextProcessor._limiter = AsyncLimiter(rate_limit_calls, rate_limit_period) ## ДОБАВЛЕНО

        self._configure_api()
        print(f"[DEBUG] Инициализация процессора для '{os.path.basename(self.instructions)}'. ID лимитера: {id(GeminiSimpleTextProcessor._limiter)}")
        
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

    async def process_text_prompt(self, agent, text_prompt: str, logger) -> str:
        """
        Отправляет текстовый промпт модели Gemini и возвращает очищенный строковый результат.

        Args:
            text_prompt (str): Входной текст для обработки (например, описание товара).
            logger: Объект логгера для записи сообщений.

        Returns:
            str: Очищенный ответ от модели (тип товара) или пустая строка в случае ошибки.
        """
        async with GeminiSimpleTextProcessor._limiter: ## ИЗМЕНЕНО (использование лимитера)
        ###async with GeminiSimpleTextProcessor._semaphore: ## ДОБАВЛЕНО (использование семафора)
            try:
                # Инструкции для модели
                # Читаем инструкции для модели
                ### if not os.path.exists(self.instructions_file):
                ###     logger.error(f"Файл инструкций '{self.instructions_file}' не найден.")
                ###     return ""

                ### with open(self.instructions_file, 'r', encoding='utf-8') as f:
                ###     instructions = f.read()

                # Создаем историю чата: сначала инструкции, затем пользовательский промпт
                # Включаем инструкции прямо в промпт.
                full_prompt = f"{self.instructions}\n\nInput: {text_prompt}\nOutput:"
                ###logger.info(f"{agent}")
                ###logger.info(full_prompt)


                # Отправляем запрос модели
                response = await self.model.generate_content_async(
                    contents=full_prompt,
                    generation_config=self.generation_config,
                #    safety_settings={
                #        'HARM_CATEGORY_HARASSMENT': 'BLOCK_NONE', ## ДОБАВЛЕНО
                #        'HARM_CATEGORY_HATE_SPEECH': 'BLOCK_NONE', ## ДОБАВЛЕНО
                #        'HARM_CATEGORY_SEXUALLY_EXPLICIT': 'BLOCK_NONE', ## ДОБАВЛЕНО
                #        'HARM_CATEGORY_DANGEROUS_CONTENT': 'BLOCK_NONE'} ## ДОБАВЛЕНО
                )
###                # Отправляем запрос модели
###                response = await self.model.generate_content_async(
###                    contents=full_prompt,
###                    generation_config=self.generation_config
###                )
                # Проверяем, не был ли промпт заблокирован
                if response.prompt_feedback.block_reason: ## ДОБАВЛЕНО
                    logger.error(f"Промпт был заблокирован из-за: {response.prompt_feedback.block_reason.name}") ## ДОБАВЛЕНО
                    return "" ## ДОБАВЛЕНО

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

            except google_exceptions.GoogleAPICallError as e: ## ИЗМЕНЕНО
                logger.error(f"Ошибка API Google: {e}") ## ИЗМЕНЕНО
                return "" ## ИЗМЕНЕНО
            except genai.types.BlockedPromptException as e:
                logger.error(f"Промпт был заблокирован из-за нарушения политики безопасности: {e}")
                return ""
            except genai.types.BrokenResponseException as e:
                logger.error(f"Модель вернула некорректный ответ: {e}. Возможно, параметры 'stop_sequences' были слишком агрессивными.")
                return ""
            except Exception as e:
                logger.error(f"Ошибка при обращении к Gemini API: {e}")
                return ""