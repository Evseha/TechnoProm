# result_formatter.py

from typing import Union

from .config_ import AppConfig
from .app_logger_ import AppLogger
from .kit_processor_ import KitProcessor        
from .database_handler import DatabaseHandler

class ResultFormatter():
    def __init__(self, config: AppConfig, logger: AppLogger, db_handler: DatabaseHandler, kit_processor: KitProcessor):
        self.config = config
        self.logger = logger

        self.result_output_filepath = self.config.RESULT_TXT
        self.kit_processor = kit_processor
        self.db_handler = db_handler

    def format_and_save(self, final_data: Union[dict, list]):
        """
        Принимает финальный JSON-ответ от модели (в памяти),
        извлекает 'артикул товара' и 'наименование товара'
        или сообщение об отсутствии совпадений, и сохраняет их в result.txt.
        Дополнительно вызывает KitProcessor для обработки комплектации.
        Выводит результаты в консоль.
        """
        self.logger.info(f"Начинаем постобработку финальных данных и сохранение в {self.result_output_filepath}.")
        
        main_output_line = ""
        article_for_kit_processing = None # Переменная для хранения артикула для KitProcessor

        try:
            # Проверяем, является ли это объект с сообщением "Извините, но совпадений..."
            if isinstance(final_data, dict) and "message" in final_data:
                if final_data["message"] == "Извините, но совпадений с Вашим запросом не найдено.":
                    main_output_line = final_data["message"] + "\n"
                    self.logger.info(f"Обнаружено сообщение об отсутствии совпадений: '{main_output_line.strip()}'")
                    article_for_kit_processing = "N/A" # Указываем, что артикул не найден для комплектации
                else:
                    self.logger.warning(f"Неожиданное сообщение в финальных данных: '{final_data['message']}'.")
                    main_output_line = "Ошибка: Неизвестное сообщение в финальных данных\n"
                    article_for_kit_processing = "N/A"
            # Если это список с одним JSON-объектом
            elif isinstance(final_data, list) and len(final_data) > 0 and isinstance(final_data[0], dict):
                item = final_data[0]
                article = item.get("артикул товара", "N/A")
                product_name = item.get("наименование товара", "N/A")
                main_output_line = f"{article} {product_name}\n"
                article_for_kit_processing = article # Получаем артикул для KitProcessor
            else:
                self.logger.warning(f"Неожиданный формат финальных данных: {final_data}.")
                main_output_line = "Ошибка: Неизвестный формат финальных данных\n"
                article_for_kit_processing = "N/A"

            # Вывод основного ответа модели в консоль
            print("\n--- Основной ответ модели ---")
            print(main_output_line.strip())
            print("")

            # Вызов KitProcessor для получения информации о комплектации
            kit_info_output = self.kit_processor.process_kit_by_article(article_for_kit_processing)  ## ИЗМЕНЕНО (асинхронность)

            # Вывод информации о комплектации в консоль
            print(kit_info_output.strip()) # strip() для удаления лишних переносов строк, если они есть в начале/конце

            # Объединяем основной вывод и информацию о комплектации
            full_output_content = main_output_line + kit_info_output

            # Вместо прямого сохранения передаем готовую строку в db_handler
            self.db_handler.save_final_result(full_output_content) ## ИЗМЕНЕНО

        except Exception as e:
            self.logger.error(f"Ошибка при постобработке и сохранении в '{self.result_output_filepath}': {e}")
            error_message = f"Ошибка: Непредвиденная ошибка при постобработке: {e}\n"
            print(error_message.strip()) # Вывод ошибки в консоль
            
            self.db_handler.save_final_result(error_message) ## ИЗМЕНЕНО