# main.py - ГЛАВНЫЙ СКРИПТ-ОРКЕСТРАТОР

import asyncio
import os
import json
import sys
import pandas as pd
from typing import Union

# Импорт необходимых классов
from config import AppConfig
from app_logger import AppLogger

# Импортируем обновленные классы как модули
from extract_product_type import ProductTypeExtractor
from process_features_output import DataProcessor
from extract_features_from_item import ItemFeatureExtractor
from final_model import FinalModel
from df_filtering import DataFrameFiltering
from kit_processor import KitProcessor
from initial_handler import InitialHandler  # Импортируем новый класс InitialHandler

class Orchestrator:
    """
    Класс-оркестратор, объединяющий работу четырех основных скриптов
    для комплексного извлечения характеристик товара и формирования финального вывода.
    """
    def __init__(self):
        self.config = AppConfig()
        self.logger = AppLogger("orchestrator_log.log", is_resume=False)

        # Используем пути из AppConfig
        self.input_text_filepath = self.config.PROCESSING_INPUT_FILE
        self.full_dataset_json_filepath = self.config.PROCESSING_OUTPUT_FILE
        self.extracted_features_filepath = 'extracted_features.json'
        self.result_output_filepath = 'result.txt'

        self.product_type_extractor = ProductTypeExtractor(logger=self.logger)
        self.data_processor = DataProcessor(logger=self.logger)
        self.item_feature_extractor = ItemFeatureExtractor(logger=self.logger)
        self.final_model = FinalModel(logger=self.logger)
        self.df_filterer = DataFrameFiltering()
        self.kit_processor = KitProcessor(logger=self.logger)
        
        # Инициализируем InitialHandler с параметрами из config.py
        self.initial_handler = InitialHandler(
            json_path=self.config.INITIAL_INPUT_JSON_FILE,
            matching_excel_file=self.config.MATCHING_EXCEL_FILE,
            excel_file_sheet_name=self.config.MATCHING_EXCEL_SHEET_NAME,
            excel_file_column_name=self.config.MATCHING_EXCEL_COLUMN_NAME
        )


    async def _read_input_text(self) -> str:
        """Читает входной текст из файла input.txt."""
        try:
            with open(self.input_text_filepath, 'r', encoding='utf-8') as f:
                text = f.read()
                self.logger.info(f"Входной текст успешно прочитан из '{self.input_text_filepath}'. Длина: {len(text)} символов.")
                return text
        except FileNotFoundError:
            self.logger.error(f"Файл '{self.input_text_filepath}' не найден.")
            raise
        except Exception as e:
            self.logger.error(f"Ошибка при чтении файла '{self.input_text_filepath}': {e}")
            raise

    async def _save_extracted_features(self, data: dict):
        """Сохраняет промежуточные извлеченные характеристики в extracted_features.json."""
        try:
            with open(self.extracted_features_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Промежуточные извлеченные характеристики сохранены в '{self.extracted_features_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении промежуточных характеристик в '{self.extracted_features_filepath}': {e}")


    async def _get_final_output_data(self, data: Union[dict, list]) -> Union[dict, list]:
        """
        Метод _save_final_output переименован в _get_final_output_data
        и теперь просто возвращает данные, не сохраняя их на диск.
        """
        return data

    async def _process_and_save_final_output(self, final_data: Union[dict, list]):
        """
        Принимает финальный JSON-ответ от модели (в памяти),
        извлекает 'артикул товара' и 'наименование товара'
        или сообщение об отсутствии совпадений, и сохраняет их в result.txt.
        Дополнительно вызывает KitProcessor для обработки комплектации.
        Выводит результаты в консоль.
        """
        self.logger.info(f"Начинаем постобработку финальных данных и сохранение в {self.result_output_filepath}.")
        
        main_output_line = ""
        article_for_kit_processing = None

        try:
            # Проверяем, является ли это объект с сообщением "Извините, но совпадений..."
            if isinstance(final_data, dict) and "message" in final_data:
                if final_data["message"] == "Извините, но совпадений с Вашим запросом не найдено.":
                    main_output_line = final_data["message"] + "\n"
                    self.logger.info(f"Обнаружено сообщение об отсутствии совпадений: '{main_output_line.strip()}'")
                    article_for_kit_processing = "N/A"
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
                article_for_kit_processing = article
            else:
                self.logger.warning(f"Неожиданный формат финальных данных: {final_data}.")
                main_output_line = "Ошибка: Неизвестный формат финальных данных\n"
                article_for_kit_processing = "N/A"

            # Вывод основного ответа модели в консоль
            print("\n--- Основной ответ модели ---")
            print(main_output_line.strip())
            print("")

            # Вызов KitProcessor для получения информации о комплектации
            kit_info_output = await self.kit_processor.process_kit_by_article(article_for_kit_processing)

            # Вывод информации о комплектации в консоль
            print(kit_info_output.strip())

            # Объединяем основной вывод и информацию о комплектации
            full_output_content = main_output_line + kit_info_output

            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write(full_output_content)
            self.logger.info(f"Успешно сохранено в '{self.result_output_filepath}'.")

        except Exception as e:
            self.logger.error(f"Ошибка при постобработке и сохранении в '{self.result_output_filepath}': {e}")
            error_message = f"Ошибка: Непредвиденная ошибка при постобработке: {e}\n"
            print(error_message.strip())
            with open(self.result_output_filepath, 'w', encoding='utf-8') as f_out:
                f_out.write(error_message)

    async def run_pipeline(self):
        """Запускает полный конвейер обработки."""
        
        final_output_data_for_postprocessing = None
        
        try:
            # Шаг 0: Запуск InitialHandler для создания input.txt
            self.logger.info("Запуск InitialHandler для первичной обработки данных.")
            self.initial_handler.check_similarity()
            
            # Шаг 1: Чтение входного текста из input.txt, созданного InitialHandler
            input_content_str = await self._read_input_text()
            
            try:
                # Входной файл содержит строковое представление списка, поэтому используем eval
                input_content = eval(input_content_str)
                # Извлекаем флаг из первого элемента
                initial_flag = input_content[0][0]
            except Exception as e:
                self.logger.critical(f"Не удалось распарсить содержимое input.txt: {e}")
                final_output_data_for_postprocessing = {"error": "Invalid input file content", "message": "Ошибка: Неверный формат входного файла."}
                return

            # Проверяем флаг для определения дальнейшего пути
            if initial_flag == 1:
                # Сценарий 1: Найден аналог OSTEC
                self.logger.info("Обнаружен аналог OSTEC. Пропускаем основной конвейер обработки.")
                
                # Получаем артикул OSTEC из второго элемента списка
                ostec_article = input_content[0][1]
                # Получаем наименование OSTEC из третьего элемента списка
                ostec_name = input_content[0][2]
                
                # Формируем данные для постобработки напрямую
                final_output_data_for_postprocessing = [{
                    "артикул товара": ostec_article,
                    "наименование товара": ostec_name
                }]
                
            else:
                # Сценарий 2: Аналог не найден, запускаем полный конвейер
                self.logger.info("Аналог OSTEC не найден. Запускаем полный конвейер обработки.")
                
                # Входной текст для модели - это JSON-объект с данными, когда флаг 0
                input_text_for_model = str(input_content[0][1]) # Получаем второй элемент, который является словарем
                
                # Шаг 2: Извлечение типа товара
                product_type = await self.product_type_extractor.extract_type(input_text_for_model)

                # Шаг 3: Получение списка характеристик на основе типа товара
                list_of_features = self.data_processor.get_features_list(
                    self.full_dataset_json_filepath,
                    product_type
                )
                if not list_of_features:
                    self.logger.warning(f"Не удалось получить список характеристик для типа '{product_type}'. Продолжаем с пустым списком.")

                # Шаг 4: Извлечение конкретных характеристик товара
                self.logger.info("Начинаем извлечение конкретных характеристик товара.")
                final_extracted_features = await self.item_feature_extractor.extract_features(
                    input_text_for_model,
                    list_of_features
                )

                if "error" in final_extracted_features:
                    self.logger.error(f"Произошла ошибка на этапе извлечения характеристик: {final_extracted_features.get('error', 'Неизвестная ошибка')}")
                    await self._save_extracted_features(final_extracted_features)
                    final_output_data_for_postprocessing = {"error": "Feature extraction failed", "message": final_extracted_features.get('error', 'Ошибка при извлечении характеристик.')}
                    return

                elif not final_extracted_features:
                    self.logger.warning("Извлеченные характеристики пусты. Возможно, модель не нашла данных или произошла внутренняя ошибка.")
                    await self._save_extracted_features({"status": "No features extracted", "details": "Model returned empty data or encountered an issue."})
                    final_output_data_for_postprocessing = {"status": "No features extracted", "message": "Извлеченные характеристики пусты."}
                    return

                else:
                    processed_extracted_features = self.df_filterer._check_gabarites_in_json(final_extracted_features)
                    await self._save_extracted_features(processed_extracted_features)

                # Шаг 4.5 Получение DF_type
                df_full = pd.read_json('output.json')
                df_type = df_full[df_full['тип изделия'] == product_type].copy().dropna(axis='columns', how='all')

                # Шаг 5: Загрузка filtered_DF
                filtered_json, filtered_df = self.df_filterer.extract(df_type, processed_extracted_features)
                
                if filtered_df.empty:
                    self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")

                # Шаг 6: Формирование финального вывода с помощью FinalModel
                final_output = await self.final_model.generate_final_output(
                    extracted_features=processed_extracted_features,
                    filtered_DF=filtered_df
                )
                final_output_data_for_postprocessing = await self._get_final_output_data(final_output)

        except FileNotFoundError as e:
            self.logger.critical(f"Критическая ошибка: Необходимый файл не найден: {e}")
            final_output_data_for_postprocessing = {"error": f"Critical file not found: {e}", "message": f"Ошибка: Отсутствует критический файл: {e}"}
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в конвейере: {e}")
            final_output_data_for_postprocessing = {"error": f"Unexpected critical error in pipeline: {e}", "message": f"Ошибка: Непредвиденная критическая ошибка: {e}"}
        finally:
            # Шаг 7: Постобработка и сохранение в result.txt
            if final_output_data_for_postprocessing is not None:
                await self._process_and_save_final_output(final_output_data_for_postprocessing)
            else:
                self.logger.warning("Не удалось получить данные для постобработки финального вывода.")

            self.logger.info("--- Завершено выполнение конвейера оркестратора ---")


if __name__ == "__main__":
    orchestrator = Orchestrator()
    asyncio.run(orchestrator.run_pipeline())