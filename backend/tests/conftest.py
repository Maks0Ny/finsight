import os


# Настройки приложения читаются уже при импорте модулей в pytest.
os.environ.setdefault("AUTH_SECRET_KEY", "finsight-test-only-key-for-local-pytest")
