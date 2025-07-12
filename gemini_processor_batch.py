# gemini_processor_batch.py

import google.generativeai as genai
import os
from dotenv import load_dotenv
import asyncio

class GeminiTextProcessor:
    """
    Инициализирует процессор текста Gemini.

    Args:
        api_key_env_var (str): Имя переменной окружения, содержащей API-ключ Gemini.
        instructions_file (str): Путь к файлу с инструкциями для модели.
        data_file (str): Путь к файлу с дополнительными данными для модели.
        model_name (str): Имя модели Gemini для использования (например, 'gemini-2.5-flash', 'gemini-1.0-pro').
        generation_config (dict, optional): Словарь с параметрами генерации для модели.
            Примеры ключей: 'temperature', 'top_p', 'top_k', 'max_output_tokens', 'stop_sequences'.
            По умолчанию None, что означает использование настроек по умолчанию для модели.
    """
    def __init__(self, api_key_env_var: str, instructions_file: str, 
                 data_file: str, model_name: str, generation_config: dict):
        self.api_key_env_var = api_key_env_var
        self.instructions_file = instructions_file
        self.data_file = data_file
        self.model_name = model_name 
        
        self.generation_config = generation_config if generation_config is not None else {}
        
        self._configure_api()
        self.model = genai.GenerativeModel(self.model_name) 
        
        # Атрибут для хранения имени загруженного файла, сбрасывается для каждой обработки
        self._uploaded_data_file_name = None 

    def _configure_api(self):
        """Настраивает API-ключ Gemini."""
        load_dotenv()
        try:
            API_KEY = os.getenv(self.api_key_env_var)
            if not API_KEY:
                raise ValueError(f"API-ключ Gemini не найден в переменных окружения. Убедитесь, что он установлен как {self.api_key_env_var} в вашем .env файле.")
            genai.configure(api_key=API_KEY)
        except Exception as e:
            # Перебрасываем исключение, чтобы главный скрипт мог его поймать и залогировать
            raise RuntimeError(f"Ошибка при получении API-ключа: {e}. "
                               f"Пожалуйста, убедитесь, что ваш ключ установлен как '{self.api_key_env_var}' "
                               "в файле '.env' в корневой папки проекта.")

    async def _prepare_initial_history(self):
        """Подготавливает начальную историю чата с инструкциями и данными.
           ВАЖНО: Этот метод вызывается для каждой обработки, что означает, 
           что data_file будет загружаться в File API при каждом вызове process_text_from_file.
           Механизм очистки в finally блоке process_text_from_file удалит его после использования.
        """
        initial_chat_history = []

        # Обработка файла инструкций
        if os.path.exists(self.instructions_file):
            with open(self.instructions_file, 'r', encoding='utf-8') as f:
                instructions_content = f.read().strip()
            if instructions_content:
                initial_chat_history.append({"role": "user", "parts": [instructions_content]})
                initial_chat_history.append({"role": "model", "parts": ["Ok, Я понял все инструкции."]})

        # Обработка файла данных с использованием File API
        # !!! Возвращена оригинальная логика: загрузка при каждом вызове _prepare_initial_history !!!
        if os.path.exists(self.data_file):
            try:
                # Используем asyncio.to_thread для выполнения блокирующего вызова genai.upload_file в отдельном потоке
                uploaded_file = await asyncio.to_thread(genai.upload_file, self.data_file) 
                self._uploaded_data_file_name = uploaded_file.name 
                # print(f"Файл '{self.data_file}' успешно загружен в File API с именем: {self._uploaded_data_file_name}") # Логирование через AppLogger
                initial_chat_history.append({"role": "user", "parts": ["Тут содержатся важные данные, которые ты должен использовать при подготовке своих ответов:", uploaded_file]})
                initial_chat_history.append({"role": "model", "parts": ["Понял. Я буду ссылаться на эти данные по мере необходимости."]})
            except Exception as e:
                # print(f"Ошибка при загрузке файла '{self.data_file}' через File API: {e}") # Логирование через AppLogger
                # print("Модель будет работать без дополнительных данных из этого файла.")
                self._uploaded_data_file_name = None # Убедимся, что имя файла сброшено, если загрузка не удалась
        return initial_chat_history

    async def process_text_from_file(self, input_filepath: str):
        """
        Обрабатывает текст из входного файла и возвращает ответ модели в виде JSON-строки.

        Args:
            input_filepath (str): Путь к файлу, содержащему текст для анализа.
        Returns:
            str: JSON-строка, содержащая ответ модели, без внешних `[` и `]`,
                 и без маркдаун-ограничителей.
        """
        # Сброс имени загруженного файла перед новой попыткой обработки,
        # чтобы гарантировать, что delete_file не будет вызван для предыдущего файла,
        # если текущая загрузка завершится ошибкой.
        self._uploaded_data_file_name = None 

        if not os.path.exists(input_filepath):
            raise FileNotFoundError(f"Входной файл '{input_filepath}' не найден.")

        with open(input_filepath, 'r', encoding='utf-8') as f:
            input_text = f.read().strip()

        if not input_text:
            return ""

        # _prepare_initial_history теперь снова загружает data_file в File API,
        # если он существует, и устанавливает self._uploaded_data_file_name.
        initial_history = await self._prepare_initial_history()
        
        chat = self.model.start_chat(history=initial_history) 

        try:
            prompt_with_command = ("Проанализируй следующие данные и верни результат строго в формате JSON, как указано в инструкции. "
                                   "Не пиши никаких вводных слов, пояснений или заключений. Только JSON. Даные тебе будут подаваться в виде: код\tартикул\tНаименование\tед.изм.\tКол-во в уп.\tЦена за ед. с НДС, руб.\tЦена за ед. без НДС, руб.\n\n"
                                   f"{input_text}")
            
            response = await chat.send_message_async(prompt_with_command, generation_config=self.generation_config)
            model_output = response.text
            
            # Удаление маркдаун-ограничителей
            if model_output.startswith("```json"):
                model_output = model_output[len("```json"):].lstrip() 
            if model_output.endswith("```"):
                model_output = model_output[:-len("```")].rstrip()   

            # Удаление внешних [] и возврат содержимого
            if model_output.startswith("[") and model_output.endswith("]"):
                return model_output[1:-1].strip()
            else:
                # logger.warning(f"Предупреждение: Ответ модели для '{input_filepath}' не был JSON-массивом, как ожидалось. Возвращаем как есть.")
                return model_output.strip()

        except Exception as e:
            # Перебрасываем исключение, чтобы price_ext.py мог корректно обработать
            raise 

        finally:
            # Блок для очистки: удаляем загруженный файл data.txt из File API
            # Удаляем только если self._uploaded_data_file_name был установлен (т.е., файл был успешно загружен)
            # !!! Возвращена оригинальная логика: удаление файла после каждой обработки пачки !!!
            if self._uploaded_data_file_name:
                try:
                    await asyncio.to_thread(genai.delete_file, self._uploaded_data_file_name)
                except Exception as e:
                    # print(f"Ошибка при удалении файла '{self._uploaded_data_file_name}' из File API: {e}") # Логирование через AppLogger
                    pass # Просто игнорируем ошибку удаления, она не должна прерывать процесс
                finally:
                    self._uploaded_data_file_name = None # Сбрасываем флаг после попытки удаления