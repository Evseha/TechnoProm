# src/database_loader.py
      
import pandas as pd

class DatabaseLoader:
    def __init__(self, config, logger):
        self.config = config
        self.logger = logger
        self.output_json_path = self.config.FULL_DATASET_JSON_FILRPATH
        # ... другие пути

    def load_all(self) -> dict:
        databases = {
            'full_db': self._load_main_df(),    ## Основная база продуктов в виде DataFrame	output.json
            #'concurent_vs_ostec' / 'matching_df': self._load_matching_df(),
                                                ## Таблица сопоставлений "конкурент-OSTEC"	ostec_matching_table.xlsx
            #'kits_data'                        ## Данные о комплектах	kits.json
            #'article_to_name_map'              ## Словарь "артикул -> наименование" для KitProcessor	output.json
        }
        return databases

    def _load_main_df(self) -> pd.DataFrame:
        try:
            self.logger.info(f"Загрузка основной БД из {self.output_json_path}...")
            df = pd.read_json(self.output_json_path)
            self.logger.info("Основная БД успешно загружена.")
            return df
        except Exception as e:
            self.logger.critical(f"КРИТИЧЕСКАЯ ОШИБКА: Не удалось загрузить основную БД из {self.output_json_path}: {e}. Приложение не может быть запущено.")
            raise