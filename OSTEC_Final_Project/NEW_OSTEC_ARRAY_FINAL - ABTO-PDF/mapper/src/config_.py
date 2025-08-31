# src/config_.py
from pathlib import Path

# путь к папке, в которой лежит папка с маппером
PROJECT_ROOT = Path(__file__).parent.parent.parent              ## Путь к корневой папке всего проекта

class AppConfig:
    """
    Класс для хранения всех конфигурационных параметров приложения.
    """
    NER_PATH = PROJECT_ROOT / 'ner'                             ## Путь к папке с NER
    #MAPPER_PATH = PROJECT_ROOT / 'pipeline_refactored'          ## Путь к папке с маппером
    MAPPER_PATH = PROJECT_ROOT / 'mapper'
    # Файлы
    PRICE_SOURCE_FILE = 'Price.txt' # Файл для обработки (str = 'utf-16')
    PROCESSING_INPUT_FILE = 'input.txt' # Временный файл для текущей пачки
    #PROCESSING_OUTPUT_FILE = 'output.json' # Выходной файл в json
    CHECKPOINT_FILE = 'progress.txt' # Файл-прогресс для продолжения обработки при сбое
    LOG_FILE = MAPPER_PATH / 'logs/processing_log.txt' # Логирование процесса обработки
    INSTRUCTIONS_FILE = 'instructions.txt' # Промпт для LLM
    DATA_FILE = 'data.txt' # Файл с дополнительными данными для Gemini File API
    FINAL_EXCEL_OUTPUT_FILE = 'processed_data.xlsx' # Финальный Excel файл
    EXTRACTED_FEATURES = 'extracted_features.json'  # ДОБАВЛЕНО: Извлеченные характеристики моделью 2
    RESULT_TXT = MAPPER_PATH / 'result.txt'                       # ДОБАВЛЕНО
    
    # Статичные Файлы (каталог data/)
    DATA_PATH = MAPPER_PATH / 'data'
    FULL_DATASET_JSON_FILEPATH = DATA_PATH / 'output.json'              # Полная БД товаров Ostec
    INITIAL_INPUT_JSON_FILE = DATA_PATH / 'data.json'                   # Путь к JSON-файлу с входными данными (Имитация выхода начального блока: экстракторая PDF)
    KITS_JSON_FILE = DATA_PATH / 'kits.json'                            # Путь к JSON-файлу с комплектами
    MATCHING_EXCEL_FILE = DATA_PATH / 'ostec_matching_table.xlsx'       # Путь к Excel-файлу с сопоставлениями "конкурент-Ostec"
    INSTRUCTIONS_MODEL_1 = DATA_PATH / 'instructions_model_1.txt'       # ФАйл с инструкциями (промпт) для Агента 1
    INSTRUCTIONS_MODEL_2 = DATA_PATH / 'instructions_model_2.txt'       # ФАйл с инструкциями (промпт) для Агента 2
    INSTRUCTIONS_MODEL_3 = DATA_PATH / 'instructions_model_3.txt'       # ФАйл с инструкциями (промпт) для Агента 3

    # Новые параметры для InitialHandler
    MATCHING_EXCEL_SHEET_NAME = 'list'                      # Название листа в Excel-файле
    MATCHING_EXCEL_COLUMN_NAME = 'Артикул конкурента'       # Название столбца с артикулами конкурентов
    ARTICLE_SIMILARITY_THRESHOLD = 95                       # Порог уверенности в совпадании артикулов конкурента

    # Параметры обработки пачек
    BATCH_SIZE = 45 # Размер каждой пачки для обработки (кол-во товарных позиций за раз)
    MAX_BATCH_RETRIES = 5 # Маскмимальное кол-во попыток обработки каждой пачки до корректной остановки
    BATCH_RETRY_DELAY_SECONDS = 30 # Время ожидания между попытками

    # Параметры Gemini API
    GEMINI_API_KEY_ENV_VAR = 'GEMINI_API_KEY'
    GEMINI_MODEL_NAME = 'gemini-2.5-flash' # Модель Ggemini
    
    GEMINI_SEMAPHORE_LIMIT = 4 ## ДОБАВЛЕНО (количество одновременно обрабатываемых потоков в асинхронном режиме)
    
    GEMINI_GENERATION_CONFIG = {
        "temperature": 0.1,
        # Дополнительные параметры генерации можно добавить здесь
        # "top_p": 0.95,
        # "top_k": 64,
        # "max_output_tokens": 8192,
    }
    # Параметры лимитирования запросов к Gemini API
    GEMINI_RATE_LIMIT_CALLS = 10 ## ДОБАВЛЕНО (10 запросов)
    GEMINI_RATE_LIMIT_PERIOD_SECONDS = 60 ## ДОБАВЛЕНО (в течение 60 секунд = 1 минуты)

    # Параметры NER (extract_articles_json.py)
    NER_INPUT_FOLDER = './input_json'               # Папка с входными JSON
    NER_OUTPUT_FOLDER = './ner_output_json'         # Куда сохранять результаты
    NER_MODEL_NAME = NER_PATH / 'my_ner_project_Article/output/model-best'  # Название лучшей модели
    NER_LOG_FILE = './processing_log_json.txt'       # Файл с отчётом

    # Параметры LLM
    MAX_CONCURRENT_GEMINI_REQUESTS = 5  # Максимальное количество одновременных запросов к Gemini API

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

    NOT_IGNORE_RANGE_TOLERANCE = True,  ## добавлять допуск к четким границам указанным в условии
        
    IGNORE_LIST_FILTERED_BD_BY_JSON = [
        #'длина',
        'единицы измерения',
        'артикул товара',
        'тип изделия',
        'наименование товара',
        'единицы измерения',
        'ГОСТ',
        'применимость / совместимость',
        'прочие характеристики']    ## список характеристик, которые не влияют на фильтрацию ДФ

    MEASUREMENT_TOLERANCE = {
        "длина": 50,
        "ширина": 10,
        "высота": 10,
        "толщина": 0.25
    }
    # класс InitialHandler
    ART_CONCURENT_COL = 'Артикул конкурента'
    ART_OSTEC_COL = 'Артикул OSTEC'
    NAME_OSTEC_COL = 'Наименование OSTEC новое'

    #================================================================================
    # БЛОК: НАСТРОЙКИ ОЧИСТКИ БАЗЫ ДАННЫХ ostec_matching_table.xlsx
    DB_CLEANER_LOG_FILE = MAPPER_PATH / 'logs/db_cleaner_log.txt'  # Отдельный лог-файл для очистки
    
    # Имена файлов и листов
    MATCHING_TABLE_INPUT = MATCHING_EXCEL_FILE
    MATCHING_EXCEL_SHEET_NAME = 'list' # Используем тот же, что и в основном приложении
    BACKUP_FILENAME_TEMPLATE = "{original_path}_BACKUP_{timestamp}.{extension}"
    
    # Имена колонок (важно для надежности)
    COMPETITOR_ARTICLE_COL = 'Артикул конкурента'
    OSTEC_ARTICLE_COL = 'Артикул OSTEC'
    OSTEC_NAME_COL = 'Наименование OSTEC новое'
    
    # Правила очистки
    CYRILLIC_TO_LATIN_MAP = {
        'х': 'X', 'Х': 'X', 'о': 'o', 'О': 'O', 'с': 'c', 'С': 'C',
        'а': 'a', 'А': 'A', 'р': 'p', 'Р': 'P', 'е': 'e', 'Е': 'E',
        'к': 'k', 'К': 'K', 'у': 'y', 'У': 'Y'
    }

    #================================================================================