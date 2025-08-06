# orchestrator_3in1.py - СКРИПТ-ОРКЕСТРАТОР 3-в-1

import asyncio
import pandas as pd
from typing import Union # Добавлено для типизации

# Импорт необходимых классов
from all.Technoprom.pipeline_refactored.config_ import AppConfig
from all.Technoprom.pipeline_refactored.app_logger_ import AppLogger

# Импортируем обновленные классы как модули
from extract_product_type import ProductTypeExtractor
from all.Technoprom.model_3_in_1.src.process_features_output_ import DataProcessor
from all.Technoprom.pipeline_refactored.src.extract_features_from_item_ import ItemFeatureExtractor, FeatureExtractionError
from final_model import FinalModel
from all.Technoprom.model_3_in_1.src.df_filtering_ import DataFrameFiltering
from all.Technoprom.pipeline_refactored.src.kit_processor_ import KitProcessor # Импортируем новый класс
from src.database_handler import DatabaseHandle, EmptyFileError # ДОБАВЛЕНО
from src.result_formatter import ResultFormatter                # ДОБАВЛЕНО

class Orchestrator3in1:
    """
    Класс-оркестратор, объединяющий работу четырех основных скриптов
    для комплексного извлечения характеристик товара и формирования финального вывода.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger
        
        # Получаем готовый DataFrame из словаря `db`
        self.df_full = db.get('full_db') # Используем .get для безопасности

        # Основные пути к служебным файлам
        self.input_text_filepath = self.config.PROCESSING_INPUT_FILE
        self.full_dataset_json_filepath = self.config.FULL_DATASET_JSON_FILRPATH
        self.extracted_features_filepath = self.config.EXTRACTED_FEATURES
        self.result_output_filepath = self.config.RESULT_TXT

        self.product_type_extractor = ProductTypeExtractor(logger=self.logger)
        self.data_processor = DataProcessor(logger=self.logger, db=db)
        self.item_feature_extractor = ItemFeatureExtractor(logger=self.logger)
        self.final_model = FinalModel(logger=self.logger)
        self.df_filterer = DataFrameFiltering() # Инициализируем DataFrameFiltering здесь
        self.kit_processor = KitProcessor(logger=self.logger) # Инициализируем новый класс KitProcessor
        self.db_handler = DatabaseHandle(config=self.config, logger=self.logger) # ДОБАВЛЕНО
        self.result_formatter = ResultFormatter(
            config=self.config,
            logger=self.logger,
            db_handler=self.db_handler,
            kit_processor=self.kit_processor) # ДОБАВЛЕНО

    async def find_product(self, input_text: str) -> Union[dict, list]:
        """Запускает полный конвейер обработки."""
        
        final_output_data_for_postprocessing = None # Добавлена переменная для хранения финальных данных

        try:
            ### # Шаг 1: Чтение входного текста
            ### input_text = self.db_handler.read_input_text() ## Заменить на модуль А. Егорова с проверкой на полное соответствие артикулов

            # Шаг 2: Извлечение типа товара
            product_type = await self.product_type_extractor.extract_type(input_text)

            # Шаг 3: Получение списка характеристик на основе типа товара
            list_of_features = self.data_processor.get_features_list(product_type)
            
            if not list_of_features:
                self.logger.warning(f"Не удалось получить список характеристик для типа '{product_type}'. Продолжаем с пустым списком.")

            # Шаг 4: Извлечение конкретных характеристик товара
            self.logger.info("Начинаем извлечение конкретных характеристик товара.")
            final_extracted_features = await self.item_feature_extractor.extract_features(
                input_text,
                list_of_features
            )

            # Шаг 4.5 Получение DF_type

            ### # Читаем главную БД в Датафрейм
            ### df_full = pd.read_json('output.json')

            # ДФ изделий выбранного типа
            df_type = self.df_filterer.prepare_typed_dataframe(self.df_full, product_type)
            ### df_type = df_full[df_full['тип изделия'] == product_type].copy().dropna(axis='columns', how='all')

            # Шаг 5: Загрузка filtered_DF
            processed_extracted_features, filtered_df = self.df_filterer.extract(df_type, final_extracted_features)
            
            if filtered_df.empty:
                self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")
                # Если filtered_df пуст, это может привести к тому, что final_model вернет "нет совпадений"
                # Мы не прерываемся здесь, а передаем пустой DF дальше, final_model сама решит.

            # Шаг 6: Формирование финального вывода с помощью FinalModel
            final_output = await self.final_model.generate_final_output(
                extracted_features=processed_extracted_features, # Передаем обработанные характеристики
                filtered_DF=filtered_df
            )

            # Вместо сохранения на диск, получаем данные пока для постобработки
            final_output_data_for_postprocessing = final_output

        except FileNotFoundError as e:
            self.logger.critical(f"Критическая ошибка: Необходимый файл не найден: {e}")
            final_output_data_for_postprocessing = {"error": f"Critical file not found: {e}", "message": f"Ошибка: Отсутствует критический файл: {e}"}
        
        except EmptyFileError as e:             ## ДОБАВЛЕНО
            final_output_data_for_postprocessing = {"error": "Input text is empty.", "message": "Ошибка: Входной текст пуст."}

        except FeatureExtractionError as e:     ## ДОБАВЛЕНО
            self.logger.critical(f"Критическая ошибка при извлечении характеристик: {e}")
            final_output_data_for_postprocessing = {"error": "Feature extraction failed", "message": f"Ошибка при извлечении характеристик: {e}"}
           
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в конвейере: {e}")
            final_output_data_for_postprocessing = {"error": f"Unexpected critical error in pipeline: {e}", "message": f"Ошибка: Непредвиденная критическая ошибка: {e}"}
        finally:
            # Шаг 7: Постобработка и сохранение в result.txt
            # Этот шаг будет выполнен в любом случае, если final_output_data_for_postprocessing установлен
            if final_output_data_for_postprocessing is not None:
                self.result_formatter.format_and_save(final_output_data_for_postprocessing)
            else:
                self.logger.warning("Не удалось получить данные для постобработки финального вывода.")

            self.logger.info("--- Завершено выполнение конвейера оркестратора ---")

if __name__ == "__main__":
    orchestrator = Orchestrator3in1()
    asyncio.run(orchestrator.find_product())