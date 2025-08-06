# mapper.py ## Главный оркестратор процессом разбора заявки клиента и поиска соответствующих позиций в БД заказчика

import asyncio
import pandas as pd
import json

#########################################################################
# ИНИЦИАЛИЗАЦИЯ И "СБОРКА" ПРИЛОЖЕНИЯ
#########################################################################
# 1. Импортируем все необходимые сервисы
from all.Technoprom.pipeline_refactored.config_ import AppConfig
from all.Technoprom.pipeline_refactored.app_logger_ import AppLogger
from src.database_loader import DatabaseLoader        # Сервис загрузки данных (...)
from src.file_extractor import FileExtractor          # Сервис предобработки файлов (Лесков Е.)
from src.initial_handler import InitialHandler        # Сервис "быстрого" поиска (Егоров А.)
from src.orchestrator_3in1 import Orchestrator3in1    # Наш "тяжелый" LLM-пайплайн (Степановский Д.)
from src.kit_finder import KitFinder                  # Сервис поиска комплектов (Степановский Д., Мазетова О.)
from src.report_formatter import ReportFormatter      # Сервис финального форматирования (Степановский Д.)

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
kit_finder = KitFinder(config=config, logger=logger, db=db)
report_formatter = ReportFormatter(config=config, logger=logger)

# =======================================================================
# ГЛАВНАЯ УПРАВЛЯЮЩАЯ ФУНКЦИЯ (API для Gradio)
# =======================================================================
async def process_request(filepath: str) -> list:
    """
    Полный цикл обработки одного файла заявки клиента.
    Это единственная функция, которую будет "видеть" и вызывать Gradio.
    """
    logger.info(f"Получен новый запрос на обработку файла: {filepath}")

    # 1. Извлечение позиций (Лесков Е.)
    dirty_positions = file_extractor.extract_positions(filepath)
    
    # 2. Быстрый поиск (Егоров А.)
    final_results, unprocessed_for_llm = initial_handler.process_batch(dirty_positions)
    
    # 3. Медленный LLM-поиск (Степановский Д.)
    # Эта сложная логика может быть спрятана в отдельный "менеджер задач"
    llm_results = await run_llm_tasks(unprocessed_for_llm)
    
    # ... (объединение результатов) ...
    for i, result_item in enumerate(llm_results):
        if result_item is not None:
            final_results[i] = result_item

    # 4. Поиск комплектов (Степановский Д., Мазетова О.)
    results_with_kits = kit_finder.process_batch(final_results)

    # 5. Форматирование отчета (Степановский Д.)
    final_report = report_formatter.format(results_with_kits)
    
    logger.info("Обработка запроса завершена.")
    return final_report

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
            task = asyncio.create_task(orchestrator_3in1.find_product(position))
        else:                # Для пустых мест создаем "пустую" корутину, которая мгновенно вернет None
            task = asyncio.sleep(0, result=None)
        tasks.append(task)
            
    if not tasks:
        return []

    results = await asyncio.gather(*tasks)
    logger.info("Все LLM-задачи завершены.")
    return results


# =======================================================================
# Точка входа для локальной отладки
# =======================================================================
if __name__ == "__main__":
    
    # Эта часть не будет вызываться из Gradio.
    # Она нужна только для того, чтобы запустить скрипт напрямую для теста.
    
    # 1. Получаем путь к тестовому файлу (например, из конфига)
    test_file_path = config.TEST_FILE_PATH

    # 2. Запускаем основной асинхронный процесс
    try:
        report = asyncio.run(process_request(test_file_path))
        
        # 3. Красиво печатаем результат для проверки
        logger.info(f"--- ИТОГОВЫЙ ОТЧЕТ ---\n{json.dumps(report, indent=2, ensure_ascii=False)}")

    except Exception as e:
        logger.critical(f"Критическая ошибка при выполнении mapper.py: {e}", exc_info=True)