# src/utils.py

import pandas as pd

class Utils:
    """
    Класс-контейнер для вспомогательных статических методов.
    
    Предоставляет общие, переиспользуемые функции, которые могут
    использоваться в различных частях приложения (например, для сложных
    проверок данных в DataFrame), чтобы избежать дублирования кода.
    """
    @staticmethod
    def is_column_empty_like(df: pd.DataFrame, column_name: str) -> bool:
        """
        Статический метод. Проверяет, является ли столбец "псевдопустым".
        """
        if column_name not in df.columns:
            return True

        series = df[column_name]
        series_str = series.astype(str).str.strip().str.lower()
        
        is_empty_like = (
            series_str.isin(['', 'null', 'nan', 'none']) | 
            series.isna()
        )
        
        return is_empty_like.all()