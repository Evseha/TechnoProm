# src/data_aggregator.py

from typing import List, Any

class DataAggregator:
    """
    Класс для объединения и нормализации результатов из разных источников (быстрый поиск, LLM).
    """
    def aggregate_and_normalize(self, 
                                initial_results: List[Any], 
                                llm_results: List[Any]) -> List[Any]:
        """
        Объединяет результаты и приводит их к единому формату.
        """
        # 1. Объединение результатов
        # Мы "заполняем дырки" в initial_results результатами из llm_results.
        final_results = initial_results.copy() # Создаем копию, чтобы не менять оригинал
        for i in range(len(final_results)):
            if final_results[i] is None:
                final_results[i] = llm_results[i]
        
        # 2. Нормализация результатов
        # "Распаковываем" списки из одного элемента
        for i, item in enumerate(final_results):
            if isinstance(item, list) and len(item) == 1 and isinstance(item[0], dict):
                final_results[i] = item[0]
        
        return final_results