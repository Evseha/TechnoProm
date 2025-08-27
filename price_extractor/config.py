# config.py

class AppConfig:
    """
    Класс для хранения всех конфигурационных параметров приложения.
    """
    # Файлы
    PRICE_SOURCE_FILE = 'Price.txt' # Файл для обработки (str = 'utf-16')
    PROCESSING_INPUT_FILE = 'input.txt' # Временный файл для текущей пачки
    PROCESSING_OUTPUT_FILE = 'output.json' # Выходной файл в json
    CHECKPOINT_FILE = 'progress.txt' # Файл-прогресс для продолжения обработки при сбое
    LOG_FILE = 'processing_log.txt' # Логирование процесса обработки
    INSTRUCTIONS_FILE = 'instructions.txt' # Промпт для LLM
    DATA_FILE = 'data.txt' # Файл с дополнительными данными для Gemini File API
    FINAL_EXCEL_OUTPUT_FILE = 'processed_data.xlsx' # Финальный Excel файл

    # Параметры обработки пачек
    BATCH_SIZE = 45 # Размер каждой пачки для обработки (кол-во товарных позиций за раз)
    MAX_BATCH_RETRIES = 7 # Маскмимальное кол-во попыток обработки каждой пачки до корректной остановки
    BATCH_RETRY_DELAY_SECONDS = 30 # Время ожидания между попытками

    # Параметры Gemini API
    GEMINI_API_KEY_ENV_VAR = 'GEMINI_API_KEY'
    GEMINI_MODEL_NAME = 'gemini-2.5-flash' # Модель Ggemini
    GEMINI_GENERATION_CONFIG = {
        "temperature": 0.1,
        # Дополнительные параметры генерации можно добавить здесь
        # "top_p": 0.95,
        # "top_k": 64,
        # "max_output_tokens": 8192,
    }

    # Ожидаемые ключи (поля) в JSON-объектах, строго в соответствии с инструкциями
    EXPECTED_JSON_KEYS = {
        "артикул товара",
        "тип изделия",
        "наименование товара",
        "единицы измерения",
        "ширина",
        "высота",
        "длина",
        "толщина",
        "радиус",
        "диаметр",
        "размер резьбы",
        "угол поворота",
        "минимальная ширина",
        "максимальная ширина",
        "перфорация",
        "тип покрытия/материал",
        "ГОСТ",
        "применимость / совместимость",
        "прочие характеристики"
    }