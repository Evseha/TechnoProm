import google.generativeai as genai
import os
from dotenv import load_dotenv
import asyncio

class GeminiTextProcessor:
    def __init__(self, api_key_env_var='GEMINI_API_KEY', instructions_file='instructions.txt', 
                 data_file='data.txt', model_name='gemini-2.5-flash', generation_config=None):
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
        self.api_key_env_var = api_key_env_var
        self.instructions_file = instructions_file
        self.data_file = data_file
        self.model_name = model_name 
        
        self.generation_config = generation_config if generation_config is not None else {}
        
        self._configure_api()
        self.model = genai.GenerativeModel(self.model_name) 
        
        # Добавляем атрибут для хранения имени загруженного файла (если есть)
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
            print(f"Ошибка при получении API-ключа: {e}")
            print(f"Пожалуйста, убедитесь, что ваш ключ установлен как '{self.api_key_env_var}' в файле '.env' в корневой папки проекта.")
            exit()

    async def _prepare_initial_history(self):
        """Подготавливает начальную историю чата с инструкциями и данными."""
        initial_chat_history = []

        # Обработка файла инструкций
        if os.path.exists(self.instructions_file):
            with open(self.instructions_file, 'r', encoding='utf-8') as f:
                instructions_content = f.read().strip()
            if instructions_content:
                # print(f"Загружены инструкции из файла '{self.instructions_file}'. Модель будет учитывать их.") # Убрано, чтобы не загромождать вывод
                initial_chat_history.append({"role": "user", "parts": [instructions_content]})
                initial_chat_history.append({"role": "model", "parts": ["Ok, Я понял все инструкции."]})
            # else: # Убрано, чтобы не загромождать вывод
                # print(f"Файл '{self.instructions_file}' существует, но пуст. Модель будет работать без специальных инструкций.")
        # else: # Убрано, чтобы не загромождать вывод
            # print(f"Файл '{self.instructions_file}' не найден. Модель будет работать без дополнительных данных.")

        # Обработка файла данных с использованием File API
        if os.path.exists(self.data_file):
            try:
                # print(f"Попытка загрузить файл '{self.data_file}' через File API...") # Убрано, чтобы не загромождать вывод
                # !!! Используем asyncio.to_thread для выполнения блокирующего вызова genai.upload_file в отдельном потоке !!!
                uploaded_file = await asyncio.to_thread(genai.upload_file, self.data_file) 
                self._uploaded_data_file_name = uploaded_file.name 
                print(f"Файл '{self.data_file}' успешно загружен в File API с именем: {self._uploaded_data_file_name}")
                initial_chat_history.append({"role": "user", "parts": ["Тут содержатся важные данные, которые ты должен использовать при подготовке своих ответов:", uploaded_file]})
                initial_chat_history.append({"role": "model", "parts": ["Понял. Я буду ссылаться на эти данные по мере необходимости."]})
            except Exception as e:
                print(f"Ошибка при загрузке файла '{self.data_file}' через File API: {e}")
                print("Модель будет работать без дополнительных данных из этого файла.")
                self._uploaded_data_file_name = None # Убедимся, что имя файла сброшено, если загрузка не удалась
        # else: # Убрано, чтобы не загромождать вывод
            # print(f"Файл '{self.data_file}' не найден. Модель будет работать без дополнительных данных.")
            # self._uploaded_data_file_name = None # Убедимся, что имя файла сброшено, если файл не найден

        return initial_chat_history

    async def process_text_from_file(self, input_filepath):
        """
        Обрабатывает текст из входного файла и возвращает ответ модели в виде JSON-строки.

        Args:
            input_filepath (str): Путь к файлу, содержащему текст для анализа.
        Returns:
            str: JSON-строка, содержащая ответ модели, без внешних `[` и `]`,
                 и без маркдаун-ограничителей.
        """
        if not os.path.exists(input_filepath):
            print(f"Ошибка: Входной файл '{input_filepath}' не найден.")
            return "" # Возвращаем пустую строку вместо None

        with open(input_filepath, 'r', encoding='utf-8') as f:
            input_text = f.read().strip()

        if not input_text:
            # print(f"Входной файл '{input_filepath}' пуст. Нет текста для обработки.") # Убрано, чтобы не загромождать вывод
            return "" # Возвращаем пустую строку

        initial_history = await self._prepare_initial_history()
        
        chat = self.model.start_chat(history=initial_history) 

        # print(f"\nОтправка текста из '{input_filepath}' на анализ модели...") # Убрано, чтобы не загромождать вывод
        try:
            # Формируем промпт, явно требуя JSON формат
            prompt_with_command = ("Проанализируй следующие данные и верни результат строго в формате JSON, как указано в инструкции. "
                                   "Не пиши никаких вводных слов, пояснений или заключений. Только JSON. Даные тебе будут подаваться в виде: код	артикул	Наименование	ед.изм.	Кол-во в уп.	Цена за ед. с НДС, руб.	Цена за ед. без НДС, руб.\n\n"
                                   f"{input_text}")
            
            response = await chat.send_message_async(prompt_with_command, generation_config=self.generation_config)
            model_output = response.text
            
            # Удаление маркдаун-ограничителей
            if model_output.startswith("```json"):
                model_output = model_output[len("```json"):].lstrip() # Удаляем '```json' и любой ведущий пробел/перевод строки
            if model_output.endswith("```"):
                model_output = model_output[:-len("```")].rstrip()   # Удаляем '```' и любой конечный пробел/перевод строки

            # Удаление внешних [] и возврат содержимого
            # Предполагаем, что модель возвращает JSON-массив
            if model_output.startswith("[") and model_output.endswith("]"):
                # Возвращаем содержимое массива без внешних скобок
                return model_output[1:-1].strip() # strip() для удаления возможных пробелов/переводов строк по краям
            else:
                # Если модель не вернула JSON-массив (что не ожидается), возвращаем как есть.
                # Это может привести к невалидному JSON в output.txt, если модель не следует инструкциям.
                print(f"Предупреждение: Ответ модели для '{input_filepath}' не был JSON-массивом, как ожидалось. Возвращаем как есть.")
                return model_output.strip()

        except Exception as e:
            # Перебрасываем исключение, чтобы price_ext.py мог корректно обработать
            raise 

        finally:
            # Блок для очистки: удаляем загруженный файл data.txt из File API
            if self._uploaded_data_file_name:
                # print(f"Попытка удалить файл '{self.data_file}' ({self._uploaded_data_file_name}) из File API...") # Убрано, чтобы не загромождать вывод
                try:
                    # !!! Используем asyncio.to_thread для выполнения блокирующего вызова genai.delete_file в отдельном потоке !!!
                    await asyncio.to_thread(genai.delete_file, self._uploaded_data_file_name)
                    # print(f"Файл '{self._uploaded_data_file_name}' успешно удален из File API.") # Убрано, чтобы не загромождать вывод
                except Exception as e:
                    print(f"Ошибка при удалении файла '{self._uploaded_data_file_name}' из File API: {e}")
                finally:
                    self._uploaded_data_file_name = None # Сбрасываем флаг после попытки удаления
            # else: # Убрано, чтобы не загромождать вывод
                # print("Файл данных не был загружен в File API, удаление не требуется.")