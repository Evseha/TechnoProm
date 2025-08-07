# result_formatter.py

from typing import Union, List    

from .config_ import AppConfig
from .app_logger_ import AppLogger
from .database_handler import DatabaseHandler

class ResultFormatter:
    def __init__(self, config: AppConfig, logger: AppLogger, db_handler: DatabaseHandler):
        self.config = config
        self.logger = logger
        self.db_handler = db_handler

    def format_and_save_batch(self, results_with_kits: List[dict]) -> str:
        """
        Принимает список результатов, собирает из них единый отчет и сохраняет его.
        """
        self.logger.info("Начало пакетного форматирования итогового отчета...")
        full_report_buffer = []
        
        for result_item in results_with_kits:
            # Вызываем старый метод для каждой позиции и получаем от него готовую строку отчета
            report_part = self._format_one(result_item)
            full_report_buffer.append(report_part)

        # Собираем итоговый отчет
        final_report_content = "".join(full_report_buffer)
        
        self.logger.info("--- ИТОГОВЫЙ ОТЧЕТ ---")
        self.logger.info(final_report_content.strip())

        # Сохраняем итоговый отчет
        self.db_handler.save_final_result(final_report_content)
        self.logger.info("Пакетное форматирование и сохранение завершено.")

        return final_report_content

    def _format_one(self, final_data: Union[dict, list, None]) -> str:
        """
        Принимает финальный JSON-ответ от модели (в памяти),
        извлекает 'артикул товара' и 'наименование товара' или сообщение
        об отсутствии совпадений. Выводит результаты в консоль.
        """
        
        main_output_line = ""
        kit_info_output = "" # Инициализируем пустой строкой

        # Обрабатываем случай, когда для позиции не нашлось решения (например, из-за ошибки в LLM)
        if final_data is None:
            main_output_line = "Ошибка: Результат для данной позиции отсутствует.\n"

        # Случай 1: когда результат УЖЕ содержит информацию о комплектации
        elif isinstance(final_data, dict) and "информация_о_комплектации" in final_data:
            article = final_data.get("артикул товара", "N/A")
            product_name = final_data.get("наименование товара", "N/A")
            main_output_line = f"{article} {product_name}\n"
            kit_info_output = final_data.get("информация_о_комплектации", "")

        # Случай 2: когда результат это объект с сообщением "Извините, но совпадений..."
        elif isinstance(final_data, dict) and "message" in final_data:
            if final_data["message"] == "Извините, но совпадений с Вашим запросом не найдено.":
                main_output_line = final_data["message"] + "\n"
            else:
                main_output_line = f"Ошибка: Неизвестное сообщение в финальных данных: {final_data['message']}\n"

        # Этот блок теперь обрабатывает все остальные (неожиданные) случаи
        else:
            if not (isinstance(final_data, dict) and ("информация_о_комплектации" in final_data or "message" in final_data)) and final_data is not None:
                self.logger.warning(f"Получен неожиданный формат данных: {final_data}")
            main_output_line = "Ошибка: Неизвестный формат финальных данных\n"

        # Формируем итоговую строку для ОДНОЙ позиции
        position_report = f"\n--- Позиция ---\n{main_output_line}{kit_info_output}{'-' * 15}\n"
        return position_report