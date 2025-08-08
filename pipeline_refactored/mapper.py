# mapper.py ## Главный оркестратор процессом разбора заявки клиента и поиска соответствующих позиций в БД заказчика

import asyncio
import pandas as pd
import json
### import sys

#########################################################################
# ИНИЦИАЛИЗАЦИЯ И "СБОРКА" ПРИЛОЖЕНИЯ
#########################################################################
# 1. Импортируем все необходимые сервисы
from src.config_ import AppConfig
from src.app_logger_ import AppLogger
from src.database_loader import DatabaseLoader        # Сервис загрузки данных (...)
from src.file_extractor import FileExtractor          # Сервис предобработки файлов (Лесков Е.)
from src.initial_handler_ import InitialHandler        # Сервис "быстрого" поиска (Егоров А.)
from src.orchestrator_3in1 import Orchestrator3in1    # Наш "тяжелый" LLM-пайплайн (Степановский Д.)
from src.kit_processor_ import KitProcessor           # Сервис поиска комплектов (Степановский Д., Мазетова О.)
from src.result_formatter import ResultFormatter      # Сервис финального форматирования (Степановский Д.)
from src.database_handler import DatabaseHandler


# 2. Создаем базовые компоненты: Config и Logger
config = AppConfig()
logger = AppLogger(config.LOG_FILE)

# 3. Загрузка данных (инкапсулировано)
db_loader = DatabaseLoader(config=config, logger=logger)
db = db_loader.load_all()

# 4. "Сборка" приложения: создаем экземпляры всех сервисов
file_extractor = FileExtractor(config=config, logger=logger, db=db)
initial_handler = InitialHandler(config=config, logger=logger, db=db)
orchestrator_3in1 = Orchestrator3in1(config=config, logger=logger, db=db)
kit_processor = KitProcessor(config=config, logger=logger, db=db)
db_handler = DatabaseHandler(config=config, logger=logger)
result_formatter = ResultFormatter(config=config, logger=logger, db_handler=db_handler)

# =======================================================================
# ГЛАВНАЯ УПРАВЛЯЮЩАЯ ФУНКЦИЯ (API для Gradio)
# =======================================================================
async def process_request(filepath: str) -> tuple[str, dict]:
    """
    Полный цикл обработки одного файла заявки клиента.
    Это единственная функция, которую будет "видеть" и вызывать Gradio.
    """
    logger.info(f"Получен новый запрос на обработку файла: {filepath}")

    # 1. Извлечение позиций (Лесков Е.)
    dirty_positions = file_extractor.extract_positions(filepath)
    
    # 2. Быстрый поиск (Егоров А.)
    final_results, unprocessed_for_llm = initial_handler.check_similarity(dirty_positions)
    
    # 3. Медленный LLM-поиск (Степановский Д.)
    # Эта сложная логика может быть спрятана в отдельный "менеджер задач"
    # llm_results = await run_llm_tasks(unprocessed_for_llm)
    llm_results = await run_llm_tasks_sequentially(unprocessed_for_llm) ## ДОБАВЛЕНО (для отладки)

    # ... (объединение результатов) ...
    for i, result_item in enumerate(llm_results):
        if result_item is not None:
            final_results[i] = result_item

    # НОРМАЛИЗАЦИЯ РЕЗУЛЬТАТОВ ПЕРЕД KITPROCESSOR
    for i, item in enumerate(final_results):
        # Если результат от LLM - это список с одним словарем,
        # извлекаем этот словарь, чтобы все результаты были одного типа.
        if isinstance(item, list) and len(item) == 1 and isinstance(item[0], dict):
            final_results[i] = item[0]

    # 4. Поиск комплектов (Степановский Д., Мазетова О.)
    results_with_kits = kit_processor.process_batch(final_results)

    # 5. Форматирование отчета (Степановский Д.)
    text_report, json_data = result_formatter.format_and_save_batch(results_with_kits, dirty_positions)
    
    logger.info("Обработка запроса завершена.")
    return  text_report, json_data

# =======================================================================
# Вспомогательная функция для инкапсуляции логики LLM-задач
# =======================================================================
async def run_llm_tasks(positions_to_process: list) -> list:
    """
    Принимает список необработанных позиций, запускает LLM-пайплайн
    параллельно для непустых элементов и возвращает полный список результатов.
    """
    tasks = []
    for position in positions_to_process:
        if position is not None:                        # Создаем реальную задачу
            # Преобразуем словарь в строку формата JSON для передачи в LLM-пайплайн
            position_as_string = json.dumps(position, ensure_ascii=False)

            task = asyncio.create_task(orchestrator_3in1.find_product(position_as_string))
        else:                # Для пустых мест создаем "пустую" корутину, которая мгновенно вернет None
            task = asyncio.sleep(0, result=None)
        tasks.append(task)
            
    if not tasks:
        return []

    results = await asyncio.gather(*tasks)
    logger.info("Все LLM-задачи завершены.")
    return results

async def run_llm_tasks_sequentially(positions_to_process: list) -> list:
    """
    ПОСЛЕДОВАТЕЛЬНАЯ версия run_llm_tasks для отладки.
    Обрабатывает задачи одну за другой.
    """
    results = []
    for position in positions_to_process:
        if position is not None:
            position_as_string = json.dumps(position, ensure_ascii=False)
            logger.info(f"--- Запускаем LLM-пайплайн для: {position_as_string[:100]}...")
            result = await orchestrator_3in1.find_product(position_as_string)
            results.append(result)
        else:
            results.append(None)
    
    logger.info("Все LLM-задачи завершены (последовательно).")
    return results

# =======================================================================
# Точка входа для локальной отладки
# =======================================================================
if __name__ == "__main__":
    # Эта часть не будет вызываться из Gradio.
    # Она нужна только для того, чтобы запустить скрипт напрямую для теста.
    
    # 1. Получаем путь к тестовому файлу (например, из конфига)
    test_file_path = config.PROCESSING_INPUT_FILE

    # 2. Запускаем основной асинхронный процесс
    try:
        text_report, json_data = asyncio.run(process_request(test_file_path))
        # Выводим в лог текстовый отчет
        logger.info(f"--- ИТОГОВЫЙ ТЕКСТОВЫЙ ОТЧЕТ (для файла) ---\n{text_report}")

        # Выводим в лог JSON-структуру
        logger.info(f"--- ИТОГОВЫЙ JSON (для API) ---\n{json.dumps(json_data, ensure_ascii=False, indent=2)}")

    except Exception as e:
        logger.critical(f"Критическая ошибка при выполнении mapper.py: {e}", exc_info=True)