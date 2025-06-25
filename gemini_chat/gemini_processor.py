import google.generativeai as genai
import os
from dotenv import load_dotenv

class GeminiTextProcessor:
    def __init__(self, api_key_env_var='GEMINI_API_KEY', instructions_file='instructions.txt', data_file='data.txt'):
        """
        Инициализирует процессор текста Gemini.

        Args:
            api_key_env_var (str): Имя переменной окружения, содержащей API-ключ Gemini.
            instructions_file (str): Путь к файлу с инструкциями для модели.
            data_file (str): Путь к файлу с дополнительными данными для модели.
        """
        self.api_key_env_var = api_key_env_var
        self.instructions_file = instructions_file
        self.data_file = data_file
        self._configure_api()
        self.model = genai.GenerativeModel('gemini-2.5-flash')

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

    def _prepare_initial_history(self):
        """Подготавливает начальную историю чата с инструкциями и данными."""
        initial_chat_history = []

        # Обработка файла инструкций
        if os.path.exists(self.instructions_file):
            with open(self.instructions_file, 'r', encoding='utf-8') as f:
                instructions_content = f.read().strip()
            if instructions_content:
                print(f"Загружены инструкции из файла '{self.instructions_file}'. Модель будет учитывать их.")
                initial_chat_history.append({"role": "user", "parts": [instructions_content]})
                initial_chat_history.append({"role": "model", "parts": ["Ok, Я понял все инструкции."]})
            else:
                print(f"Файл '{self.instructions_file}' существует, но пуст. Модель будет работать без специальных инструкций.")
        else:
            print(f"Файл '{self.instructions_file}' не найден. Модель будет работать без специальных инструкций.")

        # Обработка файла данных с использованием File API
        if os.path.exists(self.data_file):
            try:
                #print(f"Попытка загрузить файл '{self.data_file}' через File API...")
                uploaded_file = genai.upload_file(self.data_file)
                print(f"Файл '{self.data_file}' успешно загружен в File API с именем: {uploaded_file.name}")
                initial_chat_history.append({"role": "user", "parts": ["Тут содержатся важные данные, которые ты должен использовать при подготовке своих ответов:", uploaded_file]})
                initial_chat_history.append({"role": "model", "parts": ["Понял. Я буду ссылаться на эти данные по мере необходимости."]})
            except Exception as e:
                print(f"Ошибка при загрузке файла '{self.data_file}' через File API: {e}")
                print("Модель будет работать без дополнительных данных из этого файла.")
        else:
            print(f"Файл '{self.data_file}' не найден. Модель будет работать без дополнительных данных.")

        return initial_chat_history

    def process_text_from_file(self, input_filepath, output_filepath):
        """
        Обрабатывает текст из входного файла и записывает ответ модели в выходной файл.

        Args:
            input_filepath (str): Путь к файлу, содержащему текст для анализа.
            output_filepath (str): Путь к файлу, куда будет записан ответ модели.
        """
        if not os.path.exists(input_filepath):
            print(f"Ошибка: Входной файл '{input_filepath}' не найден.")
            return

        with open(input_filepath, 'r', encoding='utf-8') as f:
            input_text = f.read().strip()

        if not input_text:
            print(f"Входной файл '{input_filepath}' пуст. Нет текста для обработки.")
            return

        initial_history = self._prepare_initial_history()
        chat = self.model.start_chat(history=initial_history)

        #print(f"\nОтправка текста из '{input_filepath}' на анализ модели...")
        try:
            response = chat.send_message(input_text)
            model_output = response.text
            #print(f"Ответ модели получен. Запись в файл '{output_filepath}'.")

            with open(output_filepath, 'w', encoding='utf-8') as f:
                f.write(model_output)
            #print("Задача выполнена успешно.")

        except Exception as e:
            print(f"Произошла ошибка при обработке текста: {e}")
            print("Попробуйте еще раз или проверьте ваш API-ключ и подключение.")