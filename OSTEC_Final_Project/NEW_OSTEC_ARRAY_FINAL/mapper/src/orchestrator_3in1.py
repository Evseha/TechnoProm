# orchestrator_3in1.py - СКРИПТ-ОРКЕСТРАТОР 3-в-1

import asyncio
import pandas as pd

# Импорт необходимых классов
from .config_ import AppConfig
from .app_logger_ import AppLogger

# Импортируем обновленные классы как модули
from .extract_product_type_ import ProductTypeExtractor
from .process_features_output_ import DataProcessor
from .extract_features_from_item_ import ItemFeatureExtractor, FeatureExtractionError
from .final_model_ import FinalModel
from .df_filtering_ import DataFrameFiltering

class Orchestrator3in1:
    """
    Класс-оркестратор, объединяющий работу четырех основных скриптов
    для комплексного извлечения характеристик товара и формирования финального вывода.
    """
    def __init__(self, config: AppConfig, logger: AppLogger, db: dict):
        self.config = config
        self.logger = logger
        
        # Получаем готовый DataFrame из словаря `db`
        self.df_full = db['df_full']

        self.product_type_extractor = ProductTypeExtractor(config=self.config, logger=self.logger, db=db)
        self.data_processor = DataProcessor(config=self.config, logger=self.logger, db=db)
        self.item_feature_extractor = ItemFeatureExtractor(config=self.config, logger=self.logger, db=db)
        self.final_model = FinalModel(config=self.config, logger=self.logger, db=db)
        self.df_filterer = DataFrameFiltering(config=self.config, logger=self.logger, db=db) # Инициализируем DataFrameFiltering здесь

    async def find_product(self, input_text: str) -> dict|list|None:
        """Запускает полный конвейер обработки для ОДНОЙ товарной позиции."""
        
        final_output_data = None # Добавлена переменная для хранения финальных данных

        try:
            # 1: [Агент 1] Извлечение типа товара
            self.logger.info("Начинаем извлечение конкретных характеристик товара.")
            product_type = await self.product_type_extractor.extract_type(input_text)
            
            # 2: Получение списка характеристик на основе типа товара
            list_of_features = self.data_processor.get_features_list(product_type)
                        
            if not list_of_features:
                self.logger.warning(f"Не удалось получить список характеристик для типа '{product_type}'. Продолжаем с пустым списком.")

            # 3: [Агент 2] Извлечение конкретных характеристик товара
            self.logger.info("Начинаем извлечение конкретных характеристик товара.")
            final_extracted_features = await self.item_feature_extractor.extract_features(
                input_text,
                list_of_features
            )

            # 4: Получение DF_type и фильтрация
            df_type = self.df_filterer.prepare_typed_dataframe(self.df_full, product_type)
            ### df_type = df_full[df_full['тип изделия'] == product_type].copy().dropna(axis='columns', how='all')

            # 5: Загрузка filtered_DF
            processed_extracted_features, filtered_df = self.df_filterer.extract(df_type, final_extracted_features)
            
            if filtered_df.empty:
                self.logger.warning("Отфильтрованный DataFrame пуст. Это может повлиять на финальный вывод.")
                # Если filtered_df пуст, это может привести к тому, что final_model вернет "нет совпадений"
                # Мы не прерываемся здесь, а передаем пустой DF дальше, final_model сама решит.

            # 7: [Агент 3] Формирование финального вывода с помощью FinalModel
            final_output = await self.final_model.generate_final_output(
                extracted_features=processed_extracted_features, # Передаем обработанные характеристики
                filtered_DF=filtered_df
            )

            # Вместо сохранения на диск, получаем данные пока для постобработки
            final_output_data = final_output

        except FeatureExtractionError as e:
            self.logger.critical(f"Критическая ошибка при извлечении характеристик: {e}")
            final_output_data = {"error": "Feature extraction failed", "message": f"Ошибка при извлечении характеристик: {e}"}
           
        except Exception as e:
            self.logger.critical(f"Критическая непредвиденная ошибка в LLM-пайплайне для позиции '{input_text[:70]}...': {e}", exc_info=True) ###= ИЗМЕНЕНО.
            final_output_data = {"error": f"Unexpected critical error in pipeline: {e}", "message": f"Ошибка: Непредвиденная критическая ошибка: {e}"}
        
        return final_output_data