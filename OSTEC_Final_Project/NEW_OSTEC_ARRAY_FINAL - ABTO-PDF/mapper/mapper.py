# mapper.py ## Главный оркестратор процессом разбора заявки клиента и поиска соответствующих позиций в БД заказчика

from pathlib import Path
import asyncio
import pandas as pd
import json

# Импортируем все необходимые сервисы
# from src.config_ import AppConfig
# from src.app_logger_ import AppLogger
# from src.article_normalizer import ArticleNormalizer      # Сервис нормализации артикула
# from src.string_matcher import StringMatcher              # Сервис приблизительного сопоставления артикулов 
# from src.database_loader import DatabaseLoader            # Сервис загрузки данных (...)
# from src.file_extractor import FileExtractor              # Сервис предобработки файлов (Даньшова А., Лесков Е.)
# from src.ner_article_extractor import NerArticleExtractor # Сервис извлечения артикулов с помощью NER (Голдобина В., Хамидуллина Е.)
# from src.initial_handler_ import InitialHandler           # Сервис "быстрого" поиска (Егоров А.)
# from src.orchestrator_3in1 import Orchestrator3in1        # Сервис "медленного" LLM-пайплайна "3-в-1" (Козлов А., Степановский Д.)
# from src.data_aggregator import DataAggregator            # Сервис объединения результатов "быстрого" и "медленного" поиска (Козлов А.)
# from src.kit_processor_ import KitProcessor               # Сервис поиска комплектов (Степановский Д., Мазетова О.)
# from src.result_formatter import ResultFormatter          # Сервис финального форматирования (Степановский Д.)
# from src.database_handler import DatabaseHandler          # Сервис низкоуровневых операций с временными файлами проекта (чтение и запись).


from .src.config_ import AppConfig
from .src.app_logger_ import AppLogger
from .src.article_normalizer import ArticleNormalizer      # Сервис нормализации артикула
from .src.string_matcher import StringMatcher              # Сервис приблизительного сопоставления артикулов 
from .src.database_loader import DatabaseLoader            # Сервис загрузки данных (...)
from .src.file_extractor import FileExtractor              # Сервис предобработки файлов (Даньшова А., Лесков Е.)
from .src.ner_article_extractor import NerArticleExtractor # Сервис извлечения артикулов с помощью NER (Голдобина В., Хамидуллина Е.)
from .src.initial_handler_ import InitialHandler           # Сервис "быстрого" поиска (Егоров А.)
from .src.orchestrator_3in1 import Orchestrator3in1        # Сервис "медленного" LLM-пайплайна "3-в-1" (Козлов А., Степановский Д.)
from .src.data_aggregator import DataAggregator            # Сервис объединения результатов "быстрого" и "медленного" поиска (Козлов А.)
from .src.kit_processor_ import KitProcessor               # Сервис поиска комплектов (Степановский Д., Мазетова О.)
from .src.result_formatter import ResultFormatter          # Сервис финального форматирования (Степановский Д.)
from .src.database_handler import DatabaseHandler          # Сервис низкоуровневых операций с временными файлами проекта (чтение и запись).

class Mapper:
    """
    Главный класс-оркестратор. Инициализирует все сервисы
    и управляет полным циклом обработки заявки клиента в формате JSON.
    """
    def __init__(self):
        # 1. Создаем базовые компоненты: Config и Logger
        self.config = AppConfig()
        self.logger = AppLogger(self.config.LOG_FILE)

        self.logger.info(f"NER_PATH: {self.config.NER_PATH}")
        self.logger.info(f"MAPPER_PATH: {self.config.MAPPER_PATH}")

        # self.confi.2. Загрузка данных (инкапсулировано)
        db_loader = DatabaseLoader(config=self.config, logger=self.logger)
        db = db_loader.load_all()

        # 3. "Сборка" приложения: создаем экземпляры всех сервисов
        self.normalizer = ArticleNormalizer(config=self.config, logger=self.logger)
        self.matcher = StringMatcher(config=self.config, logger=self.logger)
        self.file_extractor = FileExtractor(config=self.config, logger=self.logger, db=db)
        self.ner_extractor = NerArticleExtractor(config=self.config, logger=self.logger, db=db)
        self.initial_handler = InitialHandler(config=self.config, logger=self.logger, db=db, normalizer=self.normalizer, matcher=self.matcher)
        self.orchestrator_3in1 = Orchestrator3in1(config=self.config, logger=self.logger, db=db)
        self.data_aggregator = DataAggregator()
        self.kit_processor = KitProcessor(config=self.config, logger=self.logger, db=db)
        self.db_handler = DatabaseHandler(config=self.config, logger=self.logger)
        self.result_formatter = ResultFormatter(config=self.config, logger=self.logger, db_handler=self.db_handler)


        self.llm_semaphore = asyncio.Semaphore(self.config.GEMINI_SEMAPHORE_LIMIT)
    
    async def process_request(self, dirty_positions: list[dict]) -> tuple[str, list]:
        """
        Полный цикл обработки одного файла заявки клиента.
        Это единственная функция, которую будет "видеть" и вызывать Gradio (mapper).
        На входе: 
            list(dict) - список позиций из PDF в формате JSON.
        На выходе:
            - str - найденные позиции в текстовом формате
            - list(dict) - найденные позиции в json-формате
        """
        self.logger.info(f"Получена заявка клиента в формате JSON: {len(dirty_positions)} поз.")

        # 1. Обогащение данных (NER): извлекаем пропущенные артикулы из текста
        enriched_positions = self.ner_extractor.enrich_positions(dirty_positions)

        # 2. "Быстрый" поиск (Егоров А.)
        final_results, unprocessed_for_llm = self.initial_handler.check_similarity(enriched_positions)
        
        # 3. "Основательный" LLM-поиск (Степановский Д.)
        ###llm_results = await self._run_llm_tasks(unprocessed_for_llm)
        # llm_results = await self._run_llm_tasks_sequentially(unprocessed_for_llm)
        llm_results = await self._run_llm_tasks(unprocessed_for_llm)
        # 4. Объединение и нормализация результатов "быстрого" и "медленного" поиска.
        processed_results = self.data_aggregator.aggregate_and_normalize(final_results, llm_results)

        # 5. Поиск комплектов (Степановский Д., Мазетова О.)
        results_with_kits = self.kit_processor.process_batch(processed_results)

        # 6. Форматирование отчета (Степановский Д.)
        text_report, list_json = self.result_formatter.format_and_save_batch(results_with_kits, dirty_positions)
        
        self.logger.info("Обработка запроса завершена.")
        return  text_report, list_json

    async def _run_llm_tasks(self, positions_to_process: list) -> list:
        """
        Принимает список необработанных позиций, запускает LLM-пайплайн
        параллельно для непустых элементов и возвращает полный список результатов.
        """
        # tasks = []
        # for position in positions_to_process:
        #     if position is not None:                        # Создаем реальную задачу
        #         # Преобразуем словарь в строку формата JSON для передачи в LLM-пайплайн
        #         position_as_string = json.dumps(position, ensure_ascii=False)

        #         task = asyncio.create_task(self.orchestrator_3in1.find_product(position_as_string))
        #     else:                # Для пустых мест создаем "пустую" корутину, которая мгновенно вернет None
        #         task = asyncio.sleep(0, result=None)
        #     tasks.append(task)
        
        async def limited_pipeline_task(position: dict | None):
            # Эта внутренняя функция-обертка будет ждать семафор
            # перед запуском основного, ресурсоемкого пайплайна.
            async with self.llm_semaphore:
                if position is not None:
                    position_as_string = json.dumps(position, ensure_ascii=False)
                    # Выполняем основную долгую задачу, уже находясь "под защитой" семафора
                    return await self.orchestrator_3in1.find_product(position_as_string)
                return None
            
        tasks = []
        for position in positions_to_process:
            if position is not None:
                # Создаем задачу из функции-обертки, а не напрямую из пайплайна
                task = asyncio.create_task(limited_pipeline_task(position))
            else:
                # Для пустых мест создаем "пустую" корутину, которая мгновенно вернет None
                task = asyncio.sleep(0, result=None)
            tasks.append(task)
        
        
        if not tasks:
            return []

        results = await asyncio.gather(*tasks)
        self.logger.info("Все LLM-задачи завершены.")
        return results

    async def _run_llm_tasks_sequentially(self, positions_to_process: list) -> list:
        """
        ПОСЛЕДОВАТЕЛЬНАЯ версия run_llm_tasks для отладки.
        Обрабатывает задачи одну за другой.
        """
        results = []
        for position in positions_to_process:
            if position is not None:
                position_as_string = json.dumps(position, ensure_ascii=False)
                self.logger.info(f"--- Запускаем LLM-пайплайн для: {position_as_string[:100]}...")
                result = await self.orchestrator_3in1.find_product(position_as_string)
                results.append(result)
            else:
                results.append(None)
        
        self.logger.info("Все LLM-задачи завершены (последовательно).")
        return results

# # =======================================================================
# # Точка входа для локальной отладки
# # =======================================================================
# if __name__ == "__main__":
#     # Эта часть не будет вызываться из Gradio.
#     # Она нужна только для того, чтобы запустить скрипт напрямую для теста.
    
#     mapper_instance = Mapper()
    
#     # 1. Получаем путь к тестовому файлу (например, из конфига)
#     test_file_path = mapper_instance.config.PROCESSING_INPUT_FILE

#     # 2. Запускаем основной асинхронный процесс
#     try:
#         ### Извлечение позиций (Лесков Е.)
#         dirty_positions = mapper_instance.file_extractor.extract_positions(test_file_path)

#         text_report, list_json = asyncio.run(mapper_instance.process_request(dirty_positions))
#         # Выводим в лог текстовый отчет
#         mapper_instance.logger.info(f"--- ИТОГОВЫЙ ТЕКСТОВЫЙ ОТЧЕТ (для файла) ---\n{text_report}")

#         # Выводим в лог JSON-структуру
#         mapper_instance.logger.info(f"--- ИТОГОВЫЙ JSON (для API) ---\n{json.dumps(list_json, ensure_ascii=False, indent=2)}")

#     except Exception as e:
#         mapper_instance.logger.critical(f"Критическая ошибка при выполнении mapper.py: {e}", exc_info=True)