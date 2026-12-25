# FinSight — схемы для сдачи

[Версия для печати в PDF](FinSight.pdf) · [Карта интерфейса](FRONTEND.md) · [Работа воркера](WORKER.md)

В документе приведены две диаграммы последовательности, две схемы экранов и ERD. Блоки можно править как Mermaid. В маршрутах ниже `D` обозначает `/organizations/{organization_id}/datasets/{dataset_id}`. Браузер дополнительно использует префикс `/api`, который снимают Vite или Nginx.

## 1. Загрузка выписки и проверка операций

### Схема интерфейса

```mermaid
flowchart TD
    A["Вход или регистрация"] --> B{"Есть организация?"}
    B -->|Нет| C["Создать организацию"]
    B -->|Да| D["Выбрать организацию в шапке"]
    C --> E["Датасеты"]
    D --> E
    E --> F["Ввести название и выбрать CSV или XML"]
    F --> G{"Форма корректна?"}
    G -->|Нет| F
    G -->|Да| H["Загрузить датасет"]
    H --> I["Карточка файла и статус импорта"]
    I --> J{"Результат"}
    J -->|invalid| K["Исправить файл по списку ошибок"]
    K --> F
    J -->|failed| L["Повторить обработку"]
    L --> I
    J -->|ready| M["Состав данных и ошибки строк"]
    M --> N["Обзор и аналитика по валюте"]
    N --> O["Перейти из категории к транзакциям"]
    O --> P["Фильтры и карточка операции"]
    P --> Q["Скачать CSV выборки"]
    P --> R["Пересчитать в рубли при наличии даты и валюты"]
```

### Последовательность взаимодействия

```mermaid
sequenceDiagram
    actor U as Аналитик
    participant UI as React
    participant A as FastAPI
    participant P as PostgreSQL
    participant F as Файлы
    participant R as Redis
    participant W as Воркер
    U->>UI: Выбрать файл CSV или XML и ввести название
    UI->>A: POST /organizations/{id}/datasets/upload
    A->>P: Проверить сессию и роль
    alt Нет права загрузки
        A-->>UI: 403
    else Есть доступ
        A->>F: Сохранить файл и вычислить SHA-256
        A->>P: Сохранить datasets и событие, commit
        A->>R: RPUSH import с ID
        A-->>UI: 201, ID и статус
        alt Сообщение доставлено через Redis
            W->>R: BLPOP
            R-->>W: import и ID
        else Сообщение потеряно
            W->>P: Найти незавершённые импорты
            P-->>W: ID задания
        end
        W->>P: Захватить блокировку, начать попытку
        W->>F: Читать строки CSV или элементы transaction из XML
        loop Каждая партия до 1 000 записей
            W->>P: Операции, ошибки и счётчики
        end
        alt Нарушена структура
            W->>P: Очистить неполные данные, invalid
        else Есть корректные строки
            W->>P: Статус ready и событие
        end
        loop Пока выполняется импорт
            UI->>A: GET D
            A->>P: Получить состояние
            A-->>UI: Статус и число строк
        end
        UI->>A: GET D/issues и D/profile
        A-->>UI: Ошибки, валюты, суммы и метки
        U->>UI: Выбрать период и категорию
        UI->>A: GET D/transactions с фильтрами
        A->>P: Выбрать строки и агрегаты
        A-->>UI: Страница и итоги
    end
```

## 2. Обучение, проверка и выгрузка прогнозов

### Схема интерфейса

```mermaid
flowchart TD
    A["Готовый датасет"] --> B["ML-эксперименты"]
    B --> C["Выбрать валюту, модель и признаки"]
    C --> D{"Достаточно данных?"}
    D -->|Нет| E["Подсказка о числе операций и меток"]
    E --> C
    D -->|Да| F["Параметры обучения и запуск"]
    F --> G["История запусков и число сохранённых прогнозов"]
    G --> H{"Статус запуска"}
    H -->|failed| I["Посмотреть причину и изменить параметры"]
    I --> C
    H -->|succeeded| J["Метрики и параметры модели"]
    J --> K["Прогнозы, выборка и фильтры"]
    K --> L["Почему и переход к исходной операции"]
    K --> M["Скачать прогнозы"]
    J --> N["Проверить на другом файле"]
    N --> O["Выбрать другой датасет этой организации"]
    O --> P["Новый результат без переобучения"]
    P --> K
    M --> Q["Отчёты и история выгрузок"]
    Q --> R["Скачать готовый CSV"]
```

### Последовательность взаимодействия

```mermaid
sequenceDiagram
    actor U as Аналитик
    participant UI as React
    participant A as FastAPI
    participant P as PostgreSQL
    participant R as Redis
    participant W as Воркер
    participant M as Модель NumPy
    participant F as Файлы
    alt Первый запуск
        U->>UI: Выбрать модель и валюту
        UI->>A: POST D/experiments
    else Проверка на другом файле
        U->>UI: Выбрать готовый запуск и второй датасет
        UI->>A: POST D/experiments/{id}/apply
        A->>P: Проверить исходную модель и валюту второго файла
    end
    A->>P: Права, готовность файла, создание pending
    A->>R: RPUSH experiment с ID после commit
    A-->>UI: 201, ID запуска
    W->>R: BLPOP
    R-->>W: experiment и ID
    W->>P: Захватить блокировку, running
    alt Обучение
        W->>P: Выбрать до 10 000 строк
        W->>M: Разделить данные, обучить и проверить
        M-->>W: Параметры и метрики
        W->>P: Сохранить параметры в JSONB
    else Повторное применение модели
        W->>M: Восстановить модель из исходных параметров
    end
    loop Все операции нужной валюты
        W->>P: Прочитать следующую партию
        W->>M: Получить прогнозы
        W->>P: Записать predictions и число строк
    end
    W->>P: Обновить метрики, succeeded
    UI->>A: GET D/experiments и прогнозы
    A->>P: Получить метрики и страницу
    A-->>UI: Метрики и объяснения
    U->>UI: Скачать прогнозы с фильтрами
    UI->>A: POST D/reports
    A->>P: Создать запись отчёта, commit
    A->>R: RPUSH report с ID
    A-->>UI: 201, ID отчёта
    W->>R: BLPOP
    R-->>W: report и ID
    W->>P: Выбрать строки с учётом фильтров
    W->>F: Записать временный файл и переименовать
    W->>P: Размер и статус succeeded
    UI->>A: GET D/reports/{id}
    A-->>UI: Отчёт готов
    UI->>A: GET D/reports/{id}/download
    A->>P: Повторно проверить права
    A->>F: Открыть готовый файл
    A-->>UI: text/csv
```

Реализация очереди допускает повторную доставку. Если Redis недоступен, процесс воркера опрашивает незавершённые задания в БД. Состояние и блокировка на соединении PostgreSQL защищают от одновременного выполнения одной задачи.

## 3. ERD

Показаны 12 прикладных таблиц и их основные поля. Условные обозначения — PK для первичного ключа, FK для внешнего, UK для уникального. Служебная таблица `alembic_version` не показана. Полный состав колонок задан моделями SQLAlchemy и [миграциями](../alembic/versions).

```mermaid
erDiagram
    users ||--o{ auth_session : "авторизуется"
    users ||--o{ organizations : "создаёт"
    users ||--o{ organization_memberships : "состоит"
    organizations ||--o{ organization_memberships : "включает"
    organizations ||--o{ datasets : "владеет"
    users ||--o{ datasets : "загружает"
    datasets ||--o{ dataset_import_issues : "содержит ошибки"
    datasets ||--o{ transactions : "содержит операции"
    datasets ||--o{ ml_experiments : "используется"
    users ||--o{ ml_experiments : "запускает"
    ml_experiments ||--o{ predictions : "получает"
    transactions ||--o{ predictions : "оценивается"
    datasets ||--o{ reports : "выгружается"
    users ||--o{ reports : "заказывает"
    organizations ||--o{ audit_events : "хранит журнал"
    users ||--o{ audit_events : "совершает действие"

    users {
        int id PK
        string email UK
        string password_hash
        string name
        string second_name
    }
    auth_session {
        int id PK
        int user_id FK
        string token_hash UK
        datetime expires_at
        datetime revoked_at
    }
    organizations {
        int id PK
        int created_by_user_id FK
        string slug UK
        string name
        string base_currency
        string timezone
    }
    organization_memberships {
        int id PK
        int organization_id FK
        int user_id FK
        string role
        string status
        datetime joined_at
        int membership_version
    }
    datasets {
        bigint id PK
        int organization_id FK
        int uploaded_by_user_id FK
        string storage_key UK
        string status
        bigint imported_rows
        datetime archived_at
    }
    dataset_import_issues {
        bigint id PK
        bigint dataset_id FK
        int organization_id FK
        int row_number
        string message
    }
    transactions {
        bigint id PK
        bigint dataset_id FK
        int organization_id FK
        int source_row_number
        decimal amount
        string currency
        datetime transaction_time
        smallint source_label
    }
    ml_experiments {
        bigint id PK
        bigint dataset_id FK
        int organization_id FK
        int created_by_user_id FK
        string model_type
        string status
        jsonb hyperparameters
        jsonb parameters
        jsonb metrics
        int prediction_rows
    }
    predictions {
        bigint experiment_id PK, FK
        int source_row_number PK, FK
        bigint dataset_id FK
        int organization_id FK
        string sample
        float probability
        float predicted_amount
    }
    reports {
        bigint id PK
        bigint dataset_id FK
        int organization_id FK
        int created_by_user_id FK
        string status
        string report_type
        jsonb filters
        string storage_key UK
    }
    audit_events {
        int id PK
        int organization_id FK
        int actor_user_id FK
        string action
        bigint resource_id
        datetime created_at
    }
    currency_rates {
        string currency PK
        date requested_date PK
        date rate_date
        int nominal
        decimal rubles
    }
```

- `organization_memberships` реализует связь многие ко многим. Пара `(organization_id, user_id)` уникальна. При исключении участника сохраняется запись с изменённым статусом.
- Составные внешние ключи проверяют принадлежность операций, ошибок, экспериментов и отчётов своему датасету и организации.
- Прогноз привязан к запуску по `(experiment_id, dataset_id, organization_id)` и к операции по `(dataset_id, source_row_number)`. Для каждой пары «запуск и строка» возможна только одна запись.
- `currency_rates` — общий справочник. Курс ищется по коду валюты и запрошенной дате. Прямой связи с конкретной транзакцией нет.
- `audit_events.resource_id` относится к ресурсу, определяемому типом события. Это поле без универсального внешнего ключа.
