# orchestrator.py - ГЛАВНЫЙ СКРИПТ-ОРКЕСТРАТОР

import asyncio
import os
import json
import sys

# Импорт необходимых классов
from config import AppConfig
from app_logger import AppLogger

# Импортируем обновленные классы как модули
from extract_product_type import ProductTypeExtractor
from process_features_output import DataProcessor
from extract_features_from_item import ItemFeatureExtractor


class Orchestrator:
    """
    Класс-оркестратор, объединяющий работу трех основных скриптов
    для комплексного извлечения характеристик товара.
    """
    def __init__(self):
        self.config = AppConfig()
        # Инициализируем логгер для всего процесса
        self.logger = AppLogger("orchestrator_log.log", is_resume=False)

        # Пути к входным/выходным файлам
        self.input_text_filepath = 'input.txt'
        # output.json по-прежнему нужен как источник полного датасета для определения list_of_features
        self.full_dataset_json_filepath = 'output.json' 
        self.final_output_json_filepath = 'extracted_features.json'

        # Инициализируем экземпляры классов, передавая им общий логгер
        self.product_type_extractor = ProductTypeExtractor(logger=self.logger)
        self.data_processor = DataProcessor(logger=self.logger)
        self.item_feature_extractor = ItemFeatureExtractor(logger=self.logger)

    async def _read_input_text(self) -> str:
        """Читает входной текст из input.txt."""
        if not os.path.exists(self.input_text_filepath):
            self.logger.error(f"Ошибка: Входной файл '{self.input_text_filepath}' не найден.")
            raise FileNotFoundError(f"Входной файл '{self.input_text_filepath}' не найден.")
        try:
            with open(self.input_text_filepath, 'r', encoding='utf-8') as f:
                return f.read().strip()
        except Exception as e:
            self.logger.error(f"Ошибка при чтении файла '{self.input_text_filepath}': {e}")
            raise

    async def _save_final_output(self, data: dict):
        """Сохраняет финальный JSON-выход в extracted_features.json."""
        try:
            with open(self.final_output_json_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Финальные извлеченные характеристики сохранены в '{self.final_output_json_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении финального вывода в '{self.final_output_json_filepath}': {e}")
            raise

    async def run_pipeline(self):
        """
        Запускает полный конвейер обработки:
        1. Извлекает тип товара из input.txt.
        2. Определяет список характеристик из output.json на основе типа товара.
        3. Извлекает конкретные характеристики из input.txt, используя полученный список.
        4. Сохраняет финальный результат.
        """
        self.logger.info("--- Начинаем выполнение конвейера оркестратора ---")

        try:
            # 1. Чтение input.txt
            input_text = await self._read_input_text()
            if not input_text:
                self.logger.error("Входной текст пуст. Прерывание выполнения.")
                await self._save_final_output({"error": "Input text is empty"})
                return

            # 2. Извлечение типа товара
            product_type = await self.product_type_extractor.extract_type(input_text)
            if product_type == "Неизвестный тип товара":
                self.logger.error(f"Не удалось извлечь тип товара из входного текста. Результат: '{product_type}'. Прерывание.")
                await self._save_final_output({"error": "Could not determine product type"})
                return
            self.logger.info(f"Успешно определен тип товара: '{product_type}'.")

            # 3. Определение списка характеристик на основе полного датасета и типа товара
            # NOTE: Предполагается, что output.json содержит полный набор данных для определения list_of_features.
            # Если output.json не существует или пуст, list_of_features будет пустым.
            list_of_features = self.data_processor.get_features_list(
                output_json_filepath=self.full_dataset_json_filepath,
                product_type=product_type
            )
            if not list_of_features:
                self.logger.error(f"Не удалось получить список характеристик для типа '{product_type}'. Прерывание.")
                await self._save_final_output({"error": f"Could not determine features list for type: {product_type}"})
                return
            self.logger.info(f"Получен список характеристик для извлечения ({len(list_of_features)}): {list_of_features}.")

            # 4. Извлечение конкретных характеристик из input.txt с помощью полученного списка
            final_extracted_features = await self.item_feature_extractor.extract_features(
                input_text=input_text,
                list_of_features=list_of_features
            )
            
            if "error" in final_extracted_features:
                self.logger.error(f"Произошла ошибка на этапе извлечения характеристик: {final_extracted_features.get('error', 'Неизвестная ошибка')}")
                # Ошибка уже содержит необходимую информацию, просто сохраняем ее
                await self._save_final_output(final_extracted_features)
            elif not final_extracted_features:
                self.logger.warning("Извлеченные характеристики пусты. Возможно, модель не нашла данных или произошла внутренняя ошибка.")
                await self._save_final_output({"status": "No features extracted", "details": "Model returned empty data or encountered an issue."})
            else:
                self.logger.info("Все характеристики успешно извлечены.")
                await self._save_final_output(final_extracted_features)

        except FileNotFoundError as e:
            self.logger.critical(f"Критическая ошибка: Необходимый файл не найден: {e}")
            await self._save_final_output({"error": f"Critical file not found: {e}"})
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в конвейере: {e}")
            await self._save_final_output({"error": f"Unexpected critical error in pipeline: {e}"})
        finally:
            self.logger.info("--- Завершено выполнение конвейера оркестратора ---")


if __name__ == "__main__":

    orchestrator = Orchestrator()
    asyncio.run(orchestrator.run_pipeline())