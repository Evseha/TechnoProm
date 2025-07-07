from label_studio.core.utils.io import get_data_dir
import os
import django

# Путь к базе — автоматически берём твой DATA_DIR
os.environ.setdefault('DJANGO_SETTINGS_MODULE', 'core.settings')
django.setup()

from users.models import User

users = User.objects.all()

print("\n=== Users in Label Studio ===\n")
for user in users:
    print(f"ID: {user.id} | Username: {user.username} | Email: {user.email}")
