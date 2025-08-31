import sqlite3
import json
import os
from datetime import datetime
from typing import List, Dict, Optional


class CompetitorsCatalogDB:
    """Класс для работы с базой данных competitors_catalog.db (продукция конкурентов)"""
    
    def __init__(self, db_path: str = "competitors_catalog.db"):
        self.db_path = db_path
        self.init_database()
    
    def init_database(self):
        """Инициализация базы данных при первом запуске"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Создаем таблицу для сохранения обработанных данных конкурентов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS competitor_items (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    company_name TEXT DEFAULT 'Конкурент',
                    source_file TEXT,
                    item_name TEXT NOT NULL,
                    item_description TEXT,
                    item_code TEXT,
                    quantity INTEGER DEFAULT 1,
                    raw_data TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Создаем таблицу для результатов маппинга конкурентов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS competitor_mapping_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    original_item TEXT NOT NULL,
                    mapped_item TEXT,
                    confidence REAL DEFAULT 0.0,
                    status TEXT DEFAULT 'pending',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Создаем таблицу для сессий конкурентов
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS competitor_sessions (
                    session_id TEXT PRIMARY KEY,
                    company_name TEXT DEFAULT 'Конкурент',
                    file_name TEXT,
                    total_items INTEGER DEFAULT 0,
                    processed_items INTEGER DEFAULT 0,
                    status TEXT DEFAULT 'active',
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                    updated_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            # Создаем таблицу для результатов сравнения
            cursor.execute('''
                CREATE TABLE IF NOT EXISTS comparison_results (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    session_id TEXT NOT NULL,
                    ostec_item_name TEXT,
                    competitor_item_name TEXT,
                    similarity_score REAL DEFAULT 0.0,
                    comparison_notes TEXT,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                )
            ''')
            
            conn.commit()
            conn.close()
            print(f"✅ База данных конкурентов {self.db_path} инициализирована успешно")
            
        except Exception as e:
            print(f"❌ Ошибка инициализации БД конкурентов: {e}")
    
    def save_processed_items(self, items: List[Dict], session_id: str = None, company_name: str = "Конкурент", source_file: str = "") -> str:
        """Сохранение обработанных данных конкурентов"""
        if not session_id:
            session_id = f"competitor_session_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
        
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Сохраняем сессию конкурента
            cursor.execute('''
                INSERT OR REPLACE INTO competitor_sessions 
                (session_id, company_name, file_name, total_items, status, updated_at)
                VALUES (?, ?, ?, ?, 'active', CURRENT_TIMESTAMP)
            ''', (session_id, company_name, source_file, len(items)))
            
            # Очищаем старые данные этой сессии
            cursor.execute('DELETE FROM competitor_items WHERE session_id = ?', (session_id,))
            
            # Сохраняем новые данные конкурентов
            saved_count = 0
            for item in items:
                if isinstance(item, dict):
                    # name = item.get('name', 'Неизвестно')
                    # description = item.get('description', '')
                    # code = item.get('code', '')
                    # quantity = item.get('quantity', 1)
                    
                    name = item.get('наименование товара', item.get('name', 'Неизвестно'))
                    description = item.get('описание', item.get('description', ''))
                    code = item.get('код', item.get('code', ''))
                    quantity = item.get('количество', item.get('quantity', 1))
                    raw_data = json.dumps(item, ensure_ascii=False)
                    
                    print(f"💾 СОХРАНЯЕМ В БД:")
                    print(f"  Исходный item: {item}")
                    print(f"  name: '{name}'")
                    print(f"  code: '{code}'")
                    
                    cursor.execute('''
                        INSERT INTO competitor_items 
                        (session_id, company_name, source_file, item_name, item_description, item_code, quantity, raw_data)
                        VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                    ''', (session_id, company_name, source_file, name, description, code, quantity, raw_data))
                    saved_count += 1
            
            conn.commit()
            conn.close()
            
            print(f"💾 Сохранено {saved_count} позиций конкурентов в БД с session_id: {session_id}")
            return session_id
            
        except Exception as e:
            print(f"❌ Ошибка сохранения конкурентов в БД: {e}")
            return None
    
    def get_latest_processed_items(self) -> tuple[List[Dict], str]:
        """Получение последних обработанных данных конкурентов"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Находим последнюю активную сессию конкурентов
            cursor.execute('''
                SELECT session_id, company_name, total_items, created_at 
                FROM competitor_sessions 
                WHERE status = 'active' 
                ORDER BY updated_at DESC 
                LIMIT 1
            ''')
            
            session_info = cursor.fetchone()
            if not session_info:
                conn.close()
                return [], "Нет данных конкурентов"
            
            session_id, company_name, total_items, created_at = session_info
            
            # Получаем все элементы этой сессии
            cursor.execute('''
                SELECT item_name, item_description, item_code, quantity, raw_data, company_name
                FROM competitor_items 
                WHERE session_id = ?
                ORDER BY id
            ''', (session_id,))
            
            items = []
            for row in cursor.fetchall():
                name, description, code, quantity, raw_data, comp_name = row
                
                # Восстанавливаем объект из JSON
                try:
                    item = json.loads(raw_data)
                    item['company_name'] = comp_name  # Добавляем информацию о компании
                except:
                    # ИСПРАВЛЕННЫЙ КОД:
                    item = {
                        'name': name,
                        'description': description, 
                        'code': code,
                        'quantity': quantity,
                        'company_name': comp_name,
                        # ДОБАВЛЯЕМ русские ключи для совместимости с mapper:
                        'наименование товара': name,
                        'описание': description,
                        'код': code, 
                        'количество': quantity
                    }
                                    
                items.append(item)
            
            conn.close()
            
            print(f"📖 Загружено {len(items)} позиций конкурентов из БД (сессия: {session_id})")
            return items, session_id
            
        except Exception as e:
            print(f"❌ Ошибка загрузки конкурентов из БД: {e}")
            return [], "Ошибка"
    
    def get_all_competitors_data(self) -> List[Dict]:
        """Получение всех данных конкурентов для сравнения"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT item_name, item_description, item_code, quantity, company_name, session_id
                FROM competitor_items 
                ORDER BY created_at DESC
            ''')
            
            items = []
            for row in cursor.fetchall():
                name, description, code, quantity, company_name, session_id = row
                items.append({
                    'name': name,
                    'description': description,
                    'code': code,
                    'quantity': quantity,
                    'company_name': company_name,
                    'session_id': session_id
                })
            
            conn.close()
            return items
            
        except Exception as e:
            print(f"❌ Ошибка получения всех данных конкурентов: {e}")
            return []
    
    def save_mapping_results(self, results: List[Dict], session_id: str):
        """Сохранение результатов маппинга конкурентов"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Очищаем старые результаты
            cursor.execute('DELETE FROM competitor_mapping_results WHERE session_id = ?', (session_id,))
            
            # Сохраняем новые результаты
            for result in results:
                cursor.execute('''
                    INSERT INTO competitor_mapping_results 
                    (session_id, original_item, mapped_item, confidence, status)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    session_id,
                    str(result.get('original', '')),
                    str(result.get('mapped', '')),
                    float(result.get('confidence', 0.0)),
                    result.get('status', 'completed')
                ))
            
            conn.commit()
            conn.close()
            
            print(f"💾 Сохранено {len(results)} результатов маппинга конкурентов")
            
        except Exception as e:
            print(f"❌ Ошибка сохранения результатов маппинга конкурентов: {e}")
    
    def save_comparison_results(self, comparison_results: List[Dict], session_id: str):
        """Сохранение результатов сравнения OSTEC vs конкуренты"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Очищаем старые результаты сравнения
            cursor.execute('DELETE FROM comparison_results WHERE session_id = ?', (session_id,))
            
            # Сохраняем новые результаты сравнения
            for result in comparison_results:
                cursor.execute('''
                    INSERT INTO comparison_results 
                    (session_id, ostec_item_name, competitor_item_name, similarity_score, comparison_notes)
                    VALUES (?, ?, ?, ?, ?)
                ''', (
                    session_id,
                    result.get('ostec_item', ''),
                    result.get('competitor_item', ''),
                    float(result.get('similarity_score', 0.0)),
                    result.get('notes', '')
                ))
            
            conn.commit()
            conn.close()
            
            print(f"💾 Сохранено {len(comparison_results)} результатов сравнения")
            
        except Exception as e:
            print(f"❌ Ошибка сохранения результатов сравнения: {e}")
    
    def get_database_status(self) -> str:
        """Получение статуса базы данных конкурентов"""
        try:
            conn = sqlite3.connect(self.db_path)
            cursor = conn.cursor()
            
            # Считаем сессии конкурентов
            cursor.execute('SELECT COUNT(*) FROM competitor_sessions')
            sessions_count = cursor.fetchone()[0]
            
            # Считаем общее количество элементов конкурентов
            cursor.execute('SELECT COUNT(*) FROM competitor_items')
            items_count = cursor.fetchone()[0]
            
            # Считаем результаты маппинга конкурентов
            cursor.execute('SELECT COUNT(*) FROM competitor_mapping_results')
            mappings_count = cursor.fetchone()[0]
            
            # Считаем результаты сравнения
            cursor.execute('SELECT COUNT(*) FROM comparison_results')
            comparisons_count = cursor.fetchone()[0]
            
            # Последняя активная сессия конкурентов
            cursor.execute('''
                SELECT session_id, company_name, total_items, updated_at 
                FROM competitor_sessions 
                WHERE status = 'active' 
                ORDER BY updated_at DESC 
                LIMIT 1
            ''')
            
            last_session = cursor.fetchone()
            conn.close()
            
            status = f"📊 СТАТУС БД КОНКУРЕНТОВ:\n"
            status += f"🗄️ Файл: {self.db_path}\n"
            status += f"📁 Сессий: {sessions_count}\n"
            status += f"📋 Позиций конкурентов: {items_count}\n"
            status += f"🎯 Маппингов: {mappings_count}\n"
            status += f"⚖️ Сравнений: {comparisons_count}\n"
            
            if last_session:
                session_id, company_name, total_items, updated_at = last_session
                status += f"🔄 Последняя сессия: {session_id}\n"
                status += f"🏢 Компания: {company_name}\n"
                status += f"📊 Позиций в сессии: {total_items}\n"
                status += f"⏰ Обновлено: {updated_at}\n"
            else:
                status += "❌ Активных сессий конкурентов нет\n"
            
            return status
            
        except Exception as e:
            return f"❌ Ошибка получения статуса БД конкурентов: {e}"


# 🔧 Глобальный экземпляр базы данных конкурентов
competitors_db = CompetitorsCatalogDB()