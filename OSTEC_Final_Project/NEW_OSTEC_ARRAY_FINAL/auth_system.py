import sqlite3
import hashlib
import secrets
import os
from datetime import datetime, timedelta
from typing import Optional, Tuple, Dict
from dotenv import load_dotenv # type: ignore

# Загружаем переменные окружения
load_dotenv()

class AuthSystem:
    """Система авторизации и управления пользователями"""
    
    def __init__(self):
        # Хранение токенов в памяти
        self.reset_tokens = {}
        # НОВОЕ: Административный доступ
        self.admin_access_key = os.getenv('ADMIN_ACCESS_KEY', 'default_admin_key_2024')
        self.authorized_admins = set()
        self.init_database()
    
    # НОВЫЙ МЕТОД: Проверка административного ключа
    def verify_admin_access(self, username, access_key):
        """Проверка административного доступа"""
        if access_key == self.admin_access_key:
            self.authorized_admins.add(username)
            return True, "✅ Административный доступ предоставлен"
        return False, "❌ Неверный ключ доступа"
    
    # НОВЫЙ МЕТОД: Проверка статуса админа
    def is_admin_authorized(self, username):
        """Проверка, авторизован ли пользователь как администратор"""
        return username in self.authorized_admins
    
    # НОВЫЙ МЕТОД: Отзыв админского доступа
    def revoke_admin_access(self, username):
        """Отзыв административного доступа"""
        self.authorized_admins.discard(username)
    
    def init_database(self):
        """Инициализация базы данных"""
        conn = sqlite3.connect('users.db')
        cursor = conn.cursor()
        
        cursor.execute('''
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE NOT NULL,
                email TEXT UNIQUE NOT NULL,
                password_hash TEXT NOT NULL,
                role TEXT DEFAULT 'user',
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP,
                is_active BOOLEAN DEFAULT 1
            )
        ''')
        
        conn.commit()
        conn.close()

    def hash_password(self, password):
        """Хэширование пароля"""
        return hashlib.sha256(password.encode()).hexdigest()

    def register_user(self, username, email, password, confirm_password, role):
        """Регистрация пользователя"""
        if not username or not email or not password:
            return "❌ Заполните все поля"
        
        if password != confirm_password:
            return "❌ Пароли не совпадают"
        
        if len(password) < 6:
            return "❌ Пароль должен быть минимум 6 символов"
        
        if "@" not in email:
            return "❌ Неверный формат email"
        
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            # Проверка уникальности
            cursor.execute("SELECT id FROM users WHERE username = ? OR email = ?", (username, email))
            if cursor.fetchone():
                conn.close()
                return "❌ Пользователь с таким именем или email уже существует"
            
            # Создание пользователя с выбранной ролью
            password_hash = self.hash_password(password)
            cursor.execute('''
                INSERT INTO users (username, email, password_hash, role)
                VALUES (?, ?, ?, ?)
            ''', (username, email, password_hash, role))
            
            conn.commit()
            conn.close()
            
            role_text = "Администратор" if role == "admin" else "Пользователь"
            return f"✅ {role_text} {username} успешно зарегистрирован!\n📧 Email: {email}"
            
        except Exception as e:
            return f"❌ Ошибка регистрации: {str(e)}"

    def login_user(self, username, password):
        """Вход пользователя"""
        if not username or not password:
            return False, "❌ Введите имя пользователя и пароль", {}
        
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT username, email, password_hash, role, is_active 
                FROM users WHERE username = ?
            ''', (username,))
            
            result = cursor.fetchone()
            conn.close()
            
            if not result:
                return False, "❌ Пользователь не найден", {}
            
            db_username, email, password_hash, role, is_active = result
            
            if not is_active:
                return False, "❌ Учетная запись деактивирована", {}
            
            if self.hash_password(password) != password_hash:
                return False, "❌ Неверный пароль", {}
            
            role_text = "👑 Администратор" if role == "admin" else "👤 Пользователь"
            message = f"✅ Добро пожаловать, {username}!\n{role_text}\n📧 Email: {email}\n⏰ Время входа: {datetime.now().strftime('%H:%M:%S')}"
            
            user_data = {"username": db_username, "email": email, "role": role}
            return True, message, user_data
            
        except Exception as e:
            return False, f"❌ Ошибка входа: {str(e)}", {}

    def generate_reset_token(self, email):
        """Генерация токена сброса"""
        if not email:
            return "❌ Введите email"
        
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            cursor.execute("SELECT username FROM users WHERE email = ?", (email,))
            user = cursor.fetchone()
            conn.close()
            
            if not user:
                return "❌ Пользователь с таким email не найден"
            
            # Генерация токена
            token = secrets.token_urlsafe(32)
            expiry = datetime.now() + timedelta(hours=1)
            
            self.reset_tokens[token] = {
                "email": email,
                "username": user[0],
                "expires": expiry
            }
            
            return f"✅ Токен сброса пароля создан для {email}\n\n🔑 Ваш токен:\n{token}\n\n⏰ Токен действителен до: {expiry.strftime('%H:%M:%S')}"
            
        except Exception as e:
            return f"❌ Ошибка: {str(e)}"

    def reset_password(self, token, new_password, confirm_password):
        """Сброс пароля"""
        if not token or not new_password:
            return "❌ Введите токен и новый пароль"
        
        if new_password != confirm_password:
            return "❌ Пароли не совпадают"
        
        if len(new_password) < 6:
            return "❌ Пароль должен быть минимум 6 символов"
        
        if token not in self.reset_tokens:
            return "❌ Недействительный токен"
        
        token_data = self.reset_tokens[token]
        
        if datetime.now() > token_data['expires']:
            del self.reset_tokens[token]
            return "❌ Токен истек"
        
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            new_password_hash = self.hash_password(new_password)
            cursor.execute('''
                UPDATE users SET password_hash = ? WHERE email = ?
            ''', (new_password_hash, token_data['email']))
            
            conn.commit()
            conn.close()
            
            del self.reset_tokens[token]
            
            return f"✅ Пароль успешно изменен для пользователя {token_data['username']}"
            
        except Exception as e:
            return f"❌ Ошибка: {str(e)}"

    def get_users_list(self):
        """Список пользователей"""
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            cursor.execute('''
                SELECT username, email, role, created_at, is_active 
                FROM users ORDER BY created_at DESC
            ''')
            
            users = cursor.fetchall()
            conn.close()
            
            if not users:
                return "👥 Пользователи не найдены"
            
            result = "👥 **Список пользователей:**\n\n"
            for user in users:
                username, email, role, created_at, is_active = user
                status = "🟢 Активен" if is_active else "🔴 Неактивен"
                role_emoji = "👑" if role == "admin" else "👤"
                role_text = "Администратор" if role == "admin" else "Пользователь"
                
                result += f"{role_emoji} **{username}** ({role_text})\n"
                result += f"📧 {email}\n"
                result += f"📊 {status}\n"
                result += f"📅 {created_at}\n\n"
            
            return result
            
        except Exception as e:
            return f"❌ Ошибка: {str(e)}"

    def toggle_user_status(self, username):
        """Переключение статуса пользователя"""
        if not username:
            return "❌ Введите имя пользователя"
        
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            # Получаем текущий статус
            cursor.execute("SELECT is_active, role FROM users WHERE username = ?", (username,))
            result = cursor.fetchone()
            
            if not result:
                conn.close()
                return "❌ Пользователь не найден"
            
            current_status, role = result
            new_status = not current_status
            
            # Обновляем статус
            cursor.execute("UPDATE users SET is_active = ? WHERE username = ?", (new_status, username))
            conn.commit()
            conn.close()
            
            status_text = "активирован" if new_status else "деактивирован"
            role_text = "Администратор" if role == "admin" else "Пользователь"
            
            return f"✅ {role_text} {username} {status_text}"
            
        except Exception as e:
            return f"❌ Ошибка: {str(e)}"

    def get_system_stats(self):
        """Статистика системы"""
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            # Общее количество пользователей
            cursor.execute("SELECT COUNT(*) FROM users")
            total_users = cursor.fetchone()[0]
            
            # Активные пользователи
            cursor.execute("SELECT COUNT(*) FROM users WHERE is_active = 1")
            active_users = cursor.fetchone()[0]
            
            # Администраторы
            cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'admin'")
            admin_users = cursor.fetchone()[0]
            
            # Обычные пользователи
            cursor.execute("SELECT COUNT(*) FROM users WHERE role = 'user'")
            regular_users = cursor.fetchone()[0]
            
            conn.close()
            
            # Активные токены
            active_tokens = len(self.reset_tokens)
            
            result = f"""📊 **Статистика системы OSTEC-ARRAY:**

👥 **Пользователи:**
• Всего зарегистрировано: {total_users}
• Активных: {active_users}
• Неактивных: {total_users - active_users}

🔰 **Роли:**
• 👑 Администраторы: {admin_users}
• 👤 Пользователи: {regular_users}

🔐 **Безопасность:**
• Активные токены сброса: {active_tokens}

⏰ **Время:** {datetime.now().strftime('%d.%m.%Y %H:%M:%S')}
"""
            
            return result
            
        except Exception as e:
            return f"❌ Ошибка получения статистики: {str(e)}"

    def delete_user(self, username):
        """Удаление пользователя"""
        if not username:
            return "❌ Введите имя пользователя"
        
        try:
            conn = sqlite3.connect('users.db')
            cursor = conn.cursor()
            
            # Проверяем существование пользователя
            cursor.execute("SELECT role FROM users WHERE username = ?", (username,))
            result = cursor.fetchone()
            
            if not result:
                conn.close()
                return "❌ Пользователь не найден"
            
            role = result[0]
            
            # Удаляем пользователя
            cursor.execute("DELETE FROM users WHERE username = ?", (username,))
            conn.commit()
            conn.close()
            
            role_text = "Администратор" if role == "admin" else "Пользователь"
            return f"✅ {role_text} {username} удален из системы"
            
        except Exception as e:
            return f"❌ Ошибка удаления: {str(e)}"