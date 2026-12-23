import os
import secrets
import time

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
SERVER_START = str(time.time())

KPI_NAMES = {
    "publications": "Публикации",
    "citations": "Цитирования",
    "grants": "Гранты, млн ₽",
    "defenses": "Защиты диссертаций",
    "patents": "Патенты",
}

MAX_FAILED_LOGINS = 5
LOCK_SECONDS = 60


def get_secret_key():
    key = os.environ.get("SECRET_KEY")
    if key:
        return key
    path = os.path.join(BASE_DIR, "secret.key")
    if not os.path.exists(path):
        with open(path, "w") as file:
            file.write(secrets.token_hex(32))
    with open(path) as file:
        return file.read().strip()
