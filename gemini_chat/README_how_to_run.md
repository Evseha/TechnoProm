Для запуска модели и работы с ней нобходимо:
1. создать виртуальное окружение, к примеру, python -m venv venv_tech (для Windows)
2. активировать его venv_tech/scripts/activate
3. установить все зависимости pip install -r requirements.txt (в папке уровнем выше)
4. добавить в подпапку gemini_chat файл .env, в котором будет находиться строка с Вашим API-ключеи от модели GEMINI_API_KEY=Ваш_API (ключ API можно получить бесплатно на сайте Gemini, раздел для разработчиков)
5. Запустить основной код в папке gemini_chat командой:
    - python chat_app_fileAPI.py (для чата с моделью)
    - main.py (вызов класса GeminiTextProcessor из gemini_processor.py. Данные на вход берутся из файла input.txt, результат (ответ) - в файле output.txt)
6. Файлы instructions.txt и data.txt - файл инструкций для модели и файл для дополнительной информации, базы двнных. Пока в разработке и тестировании.