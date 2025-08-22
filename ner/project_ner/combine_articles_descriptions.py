# combine_articles_descriptions.py
import pandas as pd

# Пути
input_file = "ostec_matching_table.xlsx"
output_file = "ostec_matching_table_combined.xlsx"

# Читаем Excel
df = pd.read_excel(input_file)

# Проверим названия столбцов
print("Доступные столбцы:")
print(df.columns.tolist())

# Указываем точные названия столбцов
col_article_ostec = "Артикул OSTEC"
col_name_ostec = "Наименование OSTEC новое"
col_article_comp = "Артикул конкурента"
col_name_comp = "Наименование конкурента"

# Проверка существования столбцов
required_cols = [col_article_ostec, col_name_ostec, col_article_comp, col_name_comp]
for col in required_cols:
    if col not in df.columns:
        raise ValueError(f"Столбец не найден: {col}")

# Списки для хранения данных
articles = []
descriptions = []

# Обработка строк: добавляем пары (артикул + описание), если оба не пустые
for _, row in df.iterrows():
    # Остек
    art_ostec = row[col_article_ostec]
    name_ostec = row[col_name_ostec]
    if pd.notna(art_ostec) and pd.notna(name_ostec):
        articles.append(str(art_ostec))
        descriptions.append(str(name_ostec))

    # Конкурент
    art_comp = row[col_article_comp]
    name_comp = row[col_name_comp]
    if pd.notna(art_comp) and pd.notna(name_comp):
        articles.append(str(art_comp))
        descriptions.append(str(name_comp))

# Создаём DataFrame
combined_df = pd.DataFrame({
    "Артикул": articles,
    "Описание": descriptions
})

# Сохраняем
combined_df.to_excel(output_file, index=False)

print(f"✅ Готово! Объединённый датасет сохранён в {output_file}")
print(f"📊 Количество строк: {len(combined_df)}")