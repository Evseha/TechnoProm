# result_formatter.py

from typing import Union, List, Tuple

from .config_ import AppConfig
from .app_logger_ import AppLogger
from .database_handler import DatabaseHandler

class ResultFormatter:
    def __init__(self, config: AppConfig, logger: AppLogger, db_handler: DatabaseHandler):
        self.config = config
        self.logger = logger
        self.db_handler = db_handler

    def format_and_save_batch(self, results_with_kits: List[dict], dirty_positions: List[dict]) -> Tuple[str, dict]:
        """
        Принимает список результатов, собирает текстовый отчет, сохраняет его
        и возвращает кортеж: (текстовый_отчет, json_данные).
        """
        self.logger.info("ResultFormatter. Начало пакетного форматирования итогового отчета...")

        full_report_buffer = []
        
        for i, result_item in enumerate(results_with_kits):
            # Вызываем старый метод для каждой позиции и получаем от него готовую строку отчета
            self.logger.info(f"ResultFormatter. {i}. Форматируем позицию [{result_item}]")

            report_part = self._format_one(result_item)
            self.logger.info(f"ResultFormatter. {i}. Результат [{report_part}]")

            full_report_buffer.append(report_part)


        # Собираем итоговый отчет
        final_report_content = "".join(full_report_buffer)
        
        self.logger.info("ResultFormatter. --- ИТОГОВЫЙ ОТЧЕТ ---")
        self.logger.info(final_report_content.strip())

        # Сохраняем итоговый отчет
        self.db_handler.save_final_result(final_report_content)
        self.logger.info("ResultFormatter. Пакетное форматирование и сохранение завершено.")

        # Формируем JSON-объект с "полным фаршем"
        combined_data = []
        for original, processed in zip(dirty_positions, results_with_kits):
            combined_data.append({
                "original_input": original,
                "processing_result": processed
            })
        json_output = {"results": combined_data}
        return final_report_content, json_output

    def _format_one(self, final_data: Union[dict, list, None]) -> str:
        """
        Принимает финальные данные для ОДНОЙ позиции в любом формате
        (от InitialHandler, от FinalModel, или None) и генерирует
        для нее часть итогового отчета.

        ### Принимает финальный JSON-ответ от модели (в памяти),
        ### извлекает 'артикул товара' и 'наименование товара' или сообщение
        ### об отсутствии совпадений. Выводит результаты в консоль.
        """

        buffer = ["\n--- Позиция ---"]
        ### kit_info = ""
        
        if final_data is None:
            # Случай 1: Позиция не обработана (например, ошибка в LLM)
            buffer.append("N/A N/A")

        elif isinstance(final_data, dict):
            # Случай 2: Это словарь. Может быть от InitialHandler или FinalModel.
            ### kit_info = final_data.get("информация_о_комплектации", "")

            if "артикул товара" in final_data:
                # 2а: Это результат от InitialHandler или успешный единичный результат от LLM
                article = final_data.get("артикул товара", "N/A")
                name = final_data.get("наименование товара", "N/A")
                buffer.append(f"{article} {name}")
            
            elif "message" in final_data and "совпадений" in final_data["message"]:
                # 2б: Это сообщение от LLM "совпадений не найдено"
                buffer.append(final_data["message"])
            
            elif "error" in final_data:
                # 2в: Это словарь с ошибкой от Оркестратора
                buffer.append(f"Ошибка обработки: {final_data['error']}")
            
            else:
                # 2г: Неизвестный формат словаря
                buffer.append("Ошибка: Неизвестный формат финальных данных (словарь)")
                self.logger.warning(f"Неизвестный формат словаря в ResultFormatter: {final_data}")

            # ДОБАВЛЯЕМ ФОРМАТИРОВАНИЕ НОВОГО ПОЛЯ "комплектация"
            kits = final_data.get("комплектация", [])
            if kits:
                buffer.append("\n--- Комплектация ---")
                for kit in kits:
                    buffer.append(f"Артикул: {kit['артикул_компонента']}, Кол-во: {kit['количество']}")
                    buffer.append(f"  {kit['наименование_компонента']}")

        elif isinstance(final_data, list):
            # Случай 3: Это список от FinalModel (найдено несколько совпадений)
            buffer.append("Найдено несколько возможных совпадений:")
            for item in final_data:
                if isinstance(item, dict):
                    article = item.get("артикул товара", "N/A")
                    name = item.get("наименование товара", "N/A")
                    buffer.append(f"- {article} {name}")
            # Комплекты для списка пока не обрабатываются, это можно добавить позже
            ### kit_info = final_data[0].get("информация_о_комплектации", "") if final_data else ""
            if final_data and "комплектация" in final_data[0]:
                 # Логика форматирования комплектов для списка (если понадобится в будущем)
                 pass
            
        else:
            # Случай 4: Совсем непредвиденный тип данных
            buffer.append("Ошибка: Неизвестный формат финальных данных (не None/dict/list)")
            self.logger.warning(f"Неизвестный тип данных в ResultFormatter: {type(final_data)}")

        # Добавляем информацию о комплектах (если она есть) и разделитель
        ### if kit_info:
        ###     buffer.append(kit_info)
        buffer.append('-' * 15)

        # Собираем все в одну строку с переносами
        return "\n".join(buffer) + "\n"






###         main_output_line = ""
###         kit_info_output = "" # Инициализируем пустой строкой
### 
###         # Обрабатываем случай, когда для позиции не нашлось решения (например, из-за ошибки в LLM)
###         if final_data is None:
###             main_output_line = "Ошибка: Результат для данной позиции отсутствует.\n"
### 
### 
### 
### 
###         # Случай 1: когда результат УЖЕ содержит информацию о комплектации
###         elif isinstance(final_data, dict) and "информация_о_комплектации" in final_data:
###             article = final_data.get("артикул товара", "N/A")
###             product_name = final_data.get("наименование товара", "N/A")
###             main_output_line = f"{article} {product_name}\n"
###             kit_info_output = final_data.get("информация_о_комплектации", "")
### 
###         # Случай 2: когда результат это объект с сообщением "Извините, но совпадений..."
###         elif isinstance(final_data, dict) and "message" in final_data:
###             if final_data["message"] == "Извините, но совпадений с Вашим запросом не найдено.":
###                 main_output_line = final_data["message"] + "\n"
###             else:
###                 main_output_line = f"Ошибка: Неизвестное сообщение в финальных данных: {final_data['message']}\n"
### 
###         # Этот блок теперь обрабатывает все остальные (неожиданные) случаи
###         else:
###             if not (isinstance(final_data, dict) and ("информация_о_комплектации" in final_data or "message" in final_data)) and final_data is not None:
###                 self.logger.warning(f"Получен неожиданный формат данных: {final_data}")
###             main_output_line = "Ошибка: Неизвестный формат финальных данных\n"
### 
###         # Формируем итоговую строку для ОДНОЙ позиции
###         position_report = f"\n--- Позиция ---\n{main_output_line}{kit_info_output}{'-' * 15}\n"
###         return position_report