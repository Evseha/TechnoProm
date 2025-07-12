# config.py

class AppConfig:
    """
    Класс для хранения всех конфигурационных параметров приложения.
    """
    # Файлы
    PRICE_SOURCE_FILE = 'Price.txt'
    PROCESSING_INPUT_FILE = 'input.txt' # Временный файл для текущей пачки
    PROCESSING_OUTPUT_FILE = 'output.txt'
    CHECKPOINT_FILE = 'progress.txt'
    LOG_FILE = 'processing_log.txt'
    INSTRUCTIONS_FILE = 'instructions.txt'
    DATA_FILE = 'data.txt' # Файл с дополнительными данными для Gemini File API
    FINAL_EXCEL_OUTPUT_FILE = 'processed_data.xlsx' # НОВОЕ: Путь к финальному Excel файлу

    # Параметры обработки пачек
    BATCH_SIZE = 45 
    MAX_BATCH_RETRIES = 3 
    BATCH_RETRY_DELAY_SECONDS = 30 

    # Параметры Gemini API
    GEMINI_API_KEY_ENV_VAR = 'GEMINI_API_KEY'
    GEMINI_MODEL_NAME = 'gemini-2.5-flash' # Или 'gemini-1.5-flash', 'gemini-1.5-pro'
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