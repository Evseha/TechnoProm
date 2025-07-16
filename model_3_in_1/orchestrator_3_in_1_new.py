# orchestrator.py - ГЛАВНЫЙ СКРИПТ-ОРКЕСТРАТОР

import asyncio
import os
import json
import sys
import pandas as pd

# Импорт необходимых классов
from config import AppConfig
from app_logger import AppLogger

# Импортируем обновленные классы как модули
from extract_product_type import ProductTypeExtractor
from process_features_output import DataProcessor # Убеждаемся, что импортируем только DataProcessor
from extract_features_from_item import ItemFeatureExtractor
from final_model import FinalModel # Импорт FinalModel

class Orchestrator:
    """
    Класс-оркестратор, объединяющий работу трех (теперь четырех) основных скриптов
    для комплексного извлечения характеристик товара и формирования финального вывода.
    """
    def __init__(self):
        self.config = AppConfig()
        self.logger = AppLogger("orchestrator_log.log", is_resume=False)

        self.input_text_filepath = 'input.txt'
        self.full_dataset_json_filepath = 'output.json'
        self.filtered_df_filepath = 'filtered_DF.json'
        self.final_output_json_filepath = 'final_output.json'
        self.extracted_features_filepath = 'extracted_features.json'


        self.product_type_extractor = ProductTypeExtractor(logger=self.logger)
        self.data_processor = DataProcessor(logger=self.logger)
        self.item_feature_extractor = ItemFeatureExtractor(logger=self.logger)
        self.final_model = FinalModel(logger=self.logger)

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

    async def _load_filtered_df(self) -> pd.DataFrame:
        """Загружает filtered_DF из файла filtered_DF.json."""
        if not os.path.exists(self.filtered_df_filepath):
            self.logger.warning(f"Файл '{self.filtered_df_filepath}' не найден. Возвращаем пустой DataFrame.")
            return pd.DataFrame()
        try:
            with open(self.filtered_df_filepath, 'r', encoding='utf-8') as f:
                data = json.load(f)
            df = pd.DataFrame(data)
            self.logger.info(f"Отфильтрованный DataFrame успешно загружен из '{self.filtered_df_filepath}'. Строк: {len(df)}.")
            return df
        except json.JSONDecodeError as e:
            self.logger.error(f"Ошибка декодирования JSON из '{self.filtered_df_filepath}': {e}. Возвращаем пустой DataFrame.")
            return pd.DataFrame()
        except Exception as e:
            self.logger.error(f"Ошибка при загрузке filtered_DF из '{self.filtered_df_filepath}': {e}. Возвращаем пустой DataFrame.")
            return pd.DataFrame()


    async def _save_extracted_features(self, data: dict):
        """Сохраняет промежуточные извлеченные характеристики в extracted_features.json."""
        try:
            with open(self.extracted_features_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Промежуточные извлеченные характеристики сохранены в '{self.extracted_features_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении промежуточных характеристик в '{self.extracted_features_filepath}': {e}")


    async def _save_final_output(self, data: dict):
        """Сохраняет финальный вывод в final_output.json."""
        try:
            with open(self.final_output_json_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Финальный вывод успешно сохранен в '{self.final_output_json_filepath}'.")
        except Exception as e:
            self.logger.error(f"Ошибка при сохранении финального вывода в '{self.final_output_json_filepath}': {e}")

    async def run_pipeline(self):
        """Запускает полный конвейер обработки."""
        self.logger.info("--- Начинаем выполнение конвейера оркестратора ---")
        try:
            # Шаг 1: Чтение входного текста
            input_text = await self._read_input_text()
            if not input_text:
                self.logger.critical("Входной текст пуст. Прерывание конвейера.")
                await self._save_final_output({"error": "Input text is empty."})
                return

            # Шаг 2: Извлечение типа товара
            product_type = await self.product_type_extractor.extract_type(input_text)
            self.logger.info(f"Определен тип товара: '{product_type}'.")

            # Шаг 3: Получение списка характеристик на основе типа товара
            # ИСПРАВЛЕНИЕ: Вызываем get_features_list с правильным порядком аргументов
            list_of_features = self.data_processor.get_features_list( # ИСПРАВЛЕНО ЗДЕСЬ
                self.full_dataset_json_filepath, # Первый аргумент: путь к файлу
                product_type                     # Второй аргумент: тип продукта
            )
            if not list_of_features:
                self.logger.warning(f"Не удалось получить список характеристик для типа '{product_type}'. Продолжаем с пустым списком.")

            self.logger.info(f"Сформирован список характеристик для извлечения: {list_of_features}")

            # Шаг 4: Извлечение характеристик из элемента товара
            self.logger.info("Начинаем извлечение конкретных характеристик товара.")
            final_extracted_features = await self.item_feature_extractor.extract_features(
                input_text,
                list_of_features
            )

            if "error" in final_extracted_features:
                self.logger.error(f"Произошла ошибка на этапе извлечения характеристик: {final_extracted_features.get('error', 'Неизвестная ошибка')}")
                await self._save_extracted_features(final_extracted_features)
            elif not final_extracted_features:
                self.logger.warning("Извлеченные характеристики пусты. Возможно, модель не нашла данных или произошла внутренняя ошибка.")
                await self._save_extracted_features({"status": "No features extracted", "details": "Model returned empty data or encountered an issue."})
            else:
                self.logger.info("Все характеристики успешно извлечены.")
                await self._save_extracted_features(final_extracted_features)

            # Шаг 5: Загрузка filtered_DF
            filtered_df = await self._load_filtered_df()
            if filtered_df.empty:
                self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")

            # Шаг 6: Формирование финального вывода с помощью FinalModel
            self.logger.info("Начинаем формирование финального вывода с помощью FinalModel.")
            final_output = await self.final_model.generate_final_output(
                extracted_features=final_extracted_features,
                filtered_DF=filtered_df
            )
            await self._save_final_output(final_output)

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