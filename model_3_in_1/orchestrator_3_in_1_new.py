# orchestrator.py - ГЛАВНЫЙ СКРИПТ-ОРКЕСТРАТОР

import asyncio
import os
import json
import sys
import pandas as pd # Для работы с DataFrame

# Импорт необходимых классов
from config import AppConfig
from app_logger import AppLogger

# Импортируем классы как модули
from extract_product_type import ProductTypeExtractor # Класс для извлечения типа продукта
from process_features_output import DataProcessor # Класс для обработки данных и получения списка характеристик 
from extract_features_from_item import ItemFeatureExtractor # Класс для извлечения характеристик из элемента на основе списка характеристик
from final_model import FinalModel # Класс для формирования финального вывода пайплайна (поиска подобных товаров в базе заказчика)

class Orchestrator:
    """
    Класс-оркестратор, объединяющий работу основных скриптов
    для комплексного извлечения характеристик товара и формирования финального вывода.
    """
    def __init__(self):
        self.config = AppConfig()
        # Инициализируем логгер для всего процесса
        self.logger = AppLogger("orchestrator_log.log", is_resume=False)

        # Пути к входным/выходным файлам
        self.input_text_filepath = 'input.txt'
        # output.json по-прежнему нужен как источник полного датасета для определения list_of_features
        self.full_dataset_json_filepath = 'output.json' 
        # Путь для сохранения финального вывода, будет переопределен перед сохранением
        self.final_pipeline_output_filepath = 'final_pipeline_output.json' 

        # Инициализируем экземпляры классов, передавая им общий логгер
        self.product_type_extractor = ProductTypeExtractor(logger=self.logger)
        self.data_processor = DataProcessor(logger=self.logger)
        self.item_feature_extractor = ItemFeatureExtractor(logger=self.logger)
        self.final_model = FinalModel(logger=self.logger) # <--- ИЗМЕНЕНИЕ: Инициализируем FinalModel


    async def run_pipeline(self):
        self.logger.info("--- Начинаем выполнение конвейера оркестратора ---")

        try:
            # 1. Чтение входного текста
            input_text = ""
            if os.path.exists(self.input_text_filepath):
                with open(self.input_text_filepath, 'r', encoding='utf-8') as f:
                    input_text = f.read().strip()
                if not input_text:
                    self.logger.warning(f"Файл '{self.input_text_filepath}' пуст. Завершаем работу.")
                    # return # Можно прервать выполнение, если входной файл пуст
                self.logger.info(f"Входной текст успешно прочитан из '{self.input_text_filepath}'.")
            else:
                self.logger.error(f"Входной файл '{self.input_text_filepath}' не найден.")
                raise FileNotFoundError(f"Входной файл '{self.input_text_filepath}' не найден.")


            # 2. Извлечение типа продукта
            self.logger.info("Начинаем извлечение типа продукта.")
            product_type = await self.product_type_extractor.extract_type(input_text)
            self.logger.info(f"Извлеченный тип продукта: '{product_type}'.")
            if product_type == "Неизвестный тип товара":
                self.logger.warning("Не удалось определить тип продукта. Дальнейшее извлечение характеристик может быть неточным.")

            # 3. Определение списка характеристик
            self.logger.info(f"Начинаем определение списка характеристик для типа: '{product_type}'.")
            list_of_features = self.data_processor.get_list_of_features(self.full_dataset_json_filepath, product_type)
            if not list_of_features:
                self.logger.warning(f"Список характеристик для типа '{product_type}' пуст. Возможно, данные для этого типа отсутствуют в {self.full_dataset_json_filepath}.")
            else:
                self.logger.info(f"Определен список характеристик ({len(list_of_features)}): {list_of_features}")


            # 4. Извлечение характеристик из элемента
            self.logger.info(f"Начинаем извлечение характеристик для: '{input_text[:100]}...'")
            final_extracted_features = await self.item_feature_extractor.extract_features(input_text, list_of_features)
            
            if "error" in final_extracted_features:
                self.logger.error(f"Произошла ошибка на этапе извлечения характеристик: {final_extracted_features.get('error', 'Неизвестная ошибка')}")
                # Если произошла ошибка извлечения характеристик, используем пустой словарь для final_extracted_features
                # при передаче в FinalModel, чтобы она могла корректно обработать отсутствие данных.
                final_extracted_features_for_final_model = {}
            else:
                self.logger.info("Характеристики успешно извлечены.")
                final_extracted_features_for_final_model = final_extracted_features


            # 5. Получение filtered_DF (дополнительные отфильтрованные данные)
            self.logger.info("Начинаем получение дополнительных отфильтрованных данных (filtered_DF).")
            # Для filtered_DF мы загружаем все данные из output.json.
            # Если требуется другая логика фильтрации, её следует реализовать здесь
            # или в новом методе DataProcessor.
            try:
                filtered_DF = self.data_processor._load_json_to_dataframe(self.full_dataset_json_filepath)
                self.logger.info(f"Получено {len(filtered_DF)} строк для filtered_DF из {self.full_dataset_json_filepath}.")
            except Exception as e:
                self.logger.error(f"Не удалось загрузить filtered_DF из {self.full_dataset_json_filepath}: {e}")
                filtered_DF = pd.DataFrame() # Обеспечиваем пустой DataFrame в случае ошибки

            # 6. Формирование финального вывода с помощью FinalModel
            self.logger.info("Начинаем формирование финального вывода с помощью FinalModel.")
            final_pipeline_output = await self.final_model.generate_final_output(
                extracted_features=final_extracted_features_for_final_model, # Передаем данные, даже если они пустые из-за ошибки
                filtered_DF=filtered_DF
            )

            # 7. Сохранение финального вывода
            if "error" in final_pipeline_output:
                self.logger.error(f"Произошла ошибка на этапе формирования финального вывода: {final_pipeline_output.get('error', 'Неизвестная ошибка')}")
                await self._save_final_output(final_pipeline_output)
            elif not final_pipeline_output:
                self.logger.warning("Финальный вывод пуст. Возможно, модель не нашла данных или произошла внутренняя ошибка.")
                await self._save_final_output({"status": "No final pipeline output generated", "details": "Model returned empty data or encountered an issue."})
            else:
                self.logger.info("Финальный вывод успешно сформирован.")
                await self._save_final_output(final_pipeline_output)

        except FileNotFoundError as e:
            self.logger.critical(f"Критическая ошибка: Необходимый файл не найден: {e}")
            await self._save_final_output({"error": f"Critical file not found: {e}"})
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в конвейере: {e}")
            await self._save_final_output({"error": f"Unexpected critical error in pipeline: {e}"})
        finally:
            self.logger.info("--- Завершено выполнение конвейера оркестратора ---")

    async def _save_final_output(self, data: dict):
        """Сохраняет финальные данные в JSON файл."""
        try:
            with open(self.final_pipeline_output_filepath, 'w', encoding='utf-8') as f:
                json.dump(data, f, ensure_ascii=False, indent=4)
            self.logger.info(f"Финальный вывод сохранен в '{self.final_pipeline_output_filepath}'.")
        except Exception as e:
            self.logger.error(f"Не удалось сохранить финальный вывод в файл '{self.final_pipeline_output_filepath}': {e}")


if __name__ == "__main__":
    orchestrator = Orchestrator()
    asyncio.run(orchestrator.run_pipeline())