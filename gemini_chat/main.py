import asyncio # Добавляем импорт asyncio
from gemini_processor import GeminiTextProcessor

# Оборачиваем код в асинхронную функцию
async def main():
    # Настройка для более "фактического" и "лаконичного" ответа
    factual_config = {
        "temperature": 0.3,       # Чем ниже, тем более детерминированный/фактический ответ
        #"max_output_tokens": 250000, # Длина ответа
        #"top_k": 10,              # Выбор из 10 наиболее вероятных токенов
        #"stop_sequences": ["\n\n", "КОНЕЦ"] # Остановка генерации при встрече этих строк
    }
    processor_factual = GeminiTextProcessor(generation_config=factual_config)
    
    # Теперь вызываем асинхронный метод с await
    await processor_factual.process_text_from_file('input.txt', 'output.txt')
    
    print("Обработка успешно завершена. Результаты выгружены в файл 'output.txt'.")

# Запускаем асинхронную функцию
if __name__ == "__main__":
    asyncio.run(main())