# create_robust_dataset.py
import pandas as pd
import random
import json
from pathlib import Path
from sklearn.model_selection import train_test_split
from spacy.training import offsets_to_biluo_tags
import spacy

# --- Настройки ---
excel_file = "ostec_matching_table_combined.xlsx"
output_dir = Path("A_data")
output_dir.mkdir(exist_ok=True)

# Указываем столбцы: артикул — первый, описание — второй
col_article = 0
col_description = 1

# --- Чтение и очистка данных ---
print("🔍 Чтение Excel...")
try:
    df = pd.read_excel(excel_file, header=None)
except FileNotFoundError:
    raise FileNotFoundError(f"Файл не найден: {excel_file}")

mask = df[col_article].notna() & df[col_description].notna()
df_clean = df[mask][[col_article, col_description]].drop_duplicates()

df_clean.columns = ["article", "description"]
df_clean["article"] = df_clean["article"].astype(str).str.strip()
df_clean["description"] = df_clean["description"].astype(str).str.strip()

# Фильтрация
df_clean = df_clean[
    (df_clean["article"] != "") &
    (df_clean["article"] != "0") &
    (df_clean["article"] != "(пусто)") &
    (df_clean["article"] != "нет") &
    (df_clean["description"] != "") &
    (df_clean["description"] != "нет") &
    (df_clean["description"] != "(пусто)") &
    (df_clean["description"] != "0")
]

print(f"✅ Найдено {len(df_clean)} пар артикул-описание")

# --- Создаём токенизатор с правилами ---
nlp = spacy.blank("ru")

# Добавляем артикулы как единые токены
for _, row in df_clean.iterrows():
    article = row["article"]
    if len(article) > 3:
        nlp.tokenizer.add_special_case(article, [{"ORTH": article}])

# Сохраняем токенайзер
nlp.to_disk("A_data/tokenizer")

# --- Вставка артикула ---
def insert_article_random(description, article):
    words = description.split()
    if len(words) < 2:
        return f"{article} {description}"
    pos = random.choice([0, len(words) // 2, len(words)])
    new_words = words[:pos] + [article] + words[pos:]
    return " ".join(new_words)

# --- Генерация примеров ---
def generate_examples(df):
    examples = []
    errors = 0
    misaligned = 0

    for _, row in df.iterrows():
        article = row["article"]
        desc = row["description"]
        text = insert_article_random(desc, article)

        start = text.find(article)
        if start == -1:
            errors += 1
            continue
        end = start + len(article)

        if text[start:end] != article:
            errors += 1
            continue

        # Проверка выравнивания
        doc = nlp.make_doc(text)
        tags = offsets_to_biluo_tags(doc, [(start, end, "ARTICLE")])
        if "-" in tags:
            misaligned += 1
            continue

        examples.append({
            "text": text,
            "entities": [{"start": start, "end": end, "label": "ARTICLE"}]
        })

    print(f"📊 Успешно: {len(examples)}, Ошибки: {errors}, Не выровнено: {misaligned}")
    return examples

# --- Генерация и сохранение ---
examples = generate_examples(df_clean)
if not examples:
    raise ValueError("❌ Нет валидных примеров")

train_data, temp_data = train_test_split(examples, test_size=0.2, random_state=42)
valid_data, test_data = train_test_split(temp_data, test_size=0.5, random_state=42)

def save_jsonl(data, path):
    with open(path, "w", encoding="utf-8") as f:
        for ex in data:
            f.write(json.dumps(ex, ensure_ascii=False) + "\n")

save_jsonl(train_data, output_dir / "train.jsonl")
save_jsonl(valid_data, output_dir / "valid.jsonl")
save_jsonl(test_data, output_dir / "test.jsonl")

print(f"✅ Сохранено: train={len(train_data)}, valid={len(valid_data)}, test={len(test_data)}")