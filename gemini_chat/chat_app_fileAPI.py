import google.generativeai as genai
import os
from dotenv import load_dotenv

# --- 1. Настройка API-ключа ---
load_dotenv()

try:
    API_KEY = os.getenv('GEMINI_API_KEY')
    if not API_KEY:
        raise ValueError("API-ключ Gemini не найден в переменных окружения. Убедитесь, что он установлен как GEMINI_API_KEY в вашем .env файле.")
    genai.configure(api_key=API_KEY)
except Exception as e:
    print(f"Ошибка при получении API-ключа: {e}")
    print("Пожалуйста, убедитесь, что ваш ключ установлен как 'GEMINI_API_KEY' в файле '.env' в корневой папки проекта.")
    exit()

# --- Инициализация ретривера для работы с File API ---
# Правильная инициализация для работы с файлами
# Мы будем использовать genai.upload_file и genai.get_retriever для управления файлами.
# Необходимость в отдельном "client" отпала.

# --- 2. Подготовка инструкций и данных из файлов ---
INSTRUCTIONS_FILE = 'instructions_chat.txt'
DATA_FILE = 'data.txt'
initial_chat_history = []

# Обработка файла инструкций
if os.path.exists(INSTRUCTIONS_FILE):
    with open(INSTRUCTIONS_FILE, 'r', encoding='utf-8') as f:
        instructions_content = f.read().strip()

    if instructions_content:
        print(f"Загружены инструкции из файла '{INSTRUCTIONS_FILE}'. Модель будет учитывать их.")
        initial_chat_history.append({"role": "user", "parts": [instructions_content]})
        initial_chat_history.append({"role": "model", "parts": ["Ok, Я понял все инструкции."]})
    else:
        print(f"Файл '{INSTRUCTIONS_FILE}' существует, но пуст. Модель будет работать без специальных инструкций.")
else:
    print(f"Файл '{INSTRUCTIONS_FILE}' не найден. Модель будет работать без специальных инструкций.")

# Обработка файла данных с использованием File API
if os.path.exists(DATA_FILE):
    try:
        print(f"Попытка загрузить файл '{DATA_FILE}' через File API...")
        # Загружаем файл с помощью genai.upload_file
        # Эта функция возвращает File, который можно использовать в contents.
        uploaded_file = genai.upload_file(DATA_FILE)
        print(f"Файл '{DATA_FILE}' успешно загружен в File API с именем: {uploaded_file.name}")

        # Добавляем ссылку на загруженный файл в историю чата
        initial_chat_history.append({"role": "user", "parts": ["Тут содержатся важные данные, которые ты должен использовать при подготовке своих ответов:", uploaded_file]})
        initial_chat_history.append({"role": "model", "parts": ["Понял. Я буду ссылаться на эти данные по мере необходимости."]})
    except Exception as e:
        print(f"Ошибка при загрузке файла '{DATA_FILE}' через File API: {e}")
        print("Модель будет работать без дополнительных данных из этого файла.")
else:
    print(f"Файл '{DATA_FILE}' не найден. Модель будет работать без дополнительных данных.")

# --- 3. Инициализация модели и создание сессии чата ---
model = genai.GenerativeModel('gemini-2.5-flash')

chat = model.start_chat(history=initial_chat_history)

print("\nПривет! Я Gemini. Введите 'выход' или 'exit' для завершения диалога.")
print()

# --- 4. Основной цикл диалога ---
while True:
    user_input = input("Вы: ")

    if user_input.lower() in ['выход', 'exit', 'quit']:
        print()
        print("Gemini: До свидания!")
        break

    try:
        response = chat.send_message(user_input)
        print()
        print("Gemini:", response.text)
        print('---------------------------------------------------------------------------------------------------------------------------')
        print()

    except Exception as e:
        print(f"Произошла ошибка при отправке сообщения: {e}")
        print("Попробуйте еще раз или проверьте ваш API-ключ и подключение.")