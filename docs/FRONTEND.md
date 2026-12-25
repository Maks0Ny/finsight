# FinSight — карта интерфейса

[Запуск](../README.md) · [Схемы](FRONTEND_DIAGRAMS.md) · [Тесты](TESTS.md) · [Модели](ML.md)

Точка входа — [main.tsx](../frontend/src/main.tsx). Список маршрутов находится в [AppRouter.tsx](../frontend/src/app/AppRouter.tsx). Для запуска нужны Vite, FastAPI и [воркер с Redis](WORKER.md). На машине с локальной PostgreSQL всё открывается по адресу [127.0.0.1:5173](http://127.0.0.1:5173).

## Где поправить «О нас»

- Внутри приложения [AppHeader.tsx](../frontend/src/pages/app/components/header/AppHeader.tsx) ставит «О нас» перед поиском, переключателем темы и профилем. На узком экране ссылка переносится в [боковое меню](../frontend/src/pages/app/components/sidebar/AppSidebar.tsx).
- У входа и регистрации [верхняя кнопка](../frontend/src/pages/auth/components/AuthHeader.tsx) и [ссылка «О проекте» внизу](../frontend/src/pages/auth/components/AuthFooter.tsx) ведут на `/about`.
- На [странице «О нас»](../frontend/src/pages/about/AboutPage.tsx) девять SVG непрерывно вращаются вокруг имени. В [стилях](../frontend/src/pages/about/AboutPage.module.css) `orbit` двигает картинки по кругу, `spin` вращает каждую вокруг своего центра. Один оборот по орбите занимает 36 секунд. Если в системе включено уменьшение движения, оборот занимает 90 секунд.
- Клавиша Esc возвращает на предыдущую страницу. Если ссылка открыта напрямую, вернёт на главную.

## Карта проекта

В таблице пути даны относительно [frontend/src](../frontend/src). Страница собирает компоненты, хук `use…` хранит состояние, файл `*.api.ts` отправляет запрос. Типы данных лежат в `entities`, проверки полей в `*.validation.ts`, тексты ошибок в `*.errors.ts`.

| Где вы находитесь | Файл страницы или компонента | Где искать логику |
| --- | --- | --- |
| Вход и регистрация | `pages/auth` | `features/auth/login`, `register`, `logout` |
| Меню и шапка | `pages/app/layout/AppLayout.tsx` | `pages/app/components/sidebar/sidebarNavigation.ts` и `header` |
| Создание и выбор организации | `pages/organization/CreateOrganizationPage.tsx` | `features/organization/create`, `list`, `context` и `select` |
| Команда | `pages/team/TeamPage.tsx` | `features/organization/members`, `settings` |
| Список и карточка файлов | `pages/dataset/DatasetPage.tsx`, `DatasetDetailsPage.tsx` | `features/dataset/upload`, `list` и `details` |
| Выбор датасета | `pages/dataset/DatasetLayout.tsx` | `useDatasetList` и параметр `dataset` в URL |
| Обзор и аналитика | `pages/dashboard`, `pages/analytics` | `features/analytics/summary`, графики на SVG и CSS |
| Транзакции | `pages/transactions/TransactionsPage.tsx` | `features/transactions/filters` и `list` |
| Обучение и результаты | `pages/experiments/ExperimentsPage.tsx` | `features/experiments/run` |
| Отчёты | `pages/reports/ReportsPage.tsx` | `features/reports/export` |
| Профиль и настройки | `pages/settings/SettingsPage.tsx` | `features/profile/current`, `user-menu` и `theme` |

Общие цвета и размеры лежат в [variables.css](../frontend/styles/variables.css), кнопки и таблицы в [global.css](../frontend/styles/global.css). Локальные стили ищите в `*.module.css` рядом с компонентом. Тему можно поменять в шапке или в настройках.

### Один запрос от кнопки до базы

Для добавления фильтра транзакций пройдите по цепочке сверху вниз.

1. В [TransactionFilters.tsx](../frontend/src/features/transactions/filters/TransactionFilters.tsx) добавьте поле с атрибутом `name`. [TransactionsPage.tsx](../frontend/src/pages/transactions/TransactionsPage.tsx) записывает выбор в URL.
2. В [transactionList.api.ts](../frontend/src/features/transactions/list/transactionList.api.ts) дополните `filterNames`. Этот же список использует экспорт. [httpClient.ts](../frontend/src/shared/api/httpClient.ts) добавляет токен и префикс `/api`, а [Vite](../frontend/vite.config.ts) передаёт запрос на порт 8000 без префикса.
3. На сервере откройте [processing/schemas.py](../backend/app/processing/schemas.py) и добавьте поле в `TransactionFilters`. Маршрут [router.py](../backend/app/processing/router.py) проверяет права и вызывает [service.py](../backend/app/processing/service.py).
4. Добавьте условие в `filtered_conditions` в [repository.py](../backend/app/processing/repository.py). Список, итоги и CSV используют эти условия совместно. Посмотрите, как устроены `amount_min`, `amount_max` и `row_number`.

## Что видят участники

| Действие | Наблюдатель | Аналитик | Владелец |
| --- | :---: | :---: | :---: |
| Смотреть команду, операции, графики и прогнозы | + | + | + |
| Загружать CSV и XML, запускать модели, получать выгрузки | | + | + |
| Управлять участниками и настройками организации | | | + |
| Архивировать, восстанавливать и смотреть журнал | | | + |

Права заново проверяются в FastAPI. Владелец добавляет участника по числовому ID из «Профиля». Исключение из команды сохраняет историю участия. Каждый пользователь меняет свой профиль и пароль. Смена пароля отзывает все его сессии.

## Загрузка данных

Скачайте [53 вымышленные операции](../frontend/public/finsight-example.csv) или [мультивалютный пример](../frontend/public/finsight-currency.csv). Оба формата используют UTF-8 с BOM или без него. В CSV разделителями могут служить точка с запятой, запятая и табуляция. По умолчанию лимит равен 400 МБ. API сообщает его форме через `/health/worker`.

| Поле | Примеры названий | Правило |
| --- | --- | --- |
| Сумма | `amount`, `amt`, «Сумма» | Обязательное поле. До 4 знаков после точки или запятой |
| Дата | `date`, `trans_date_trans_time`, «Дата» | ГГГГ-ММ-ДД или ДД.ММ.ГГГГ, возможно время |
| Валюта | `currency`, «Валюта» | Три латинские буквы. Пустое значение остаётся без валюты |
| Категория | `category`, «Категория» | До 150 символов |
| Описание | `description`, `merchant`, «Назначение» | До 500 символов |
| ID записи | `transaction_id`, `trans_num`, `id` | Сохраняется как текст. Повторы видны в профиле данных |
| Метка | `source_label`, `is_fraud`, «Метка» | Пустое значение, 0 или 1 |

Полный список названий есть в [csv_import.py](../backend/app/processing/csv_import.py). Остальные колонки CSV не переносятся в таблицу операций. Оригинал целиком остаётся в закрытом каталоге файлов. При структурной ошибке частичные результаты удаляются. Если неверны отдельные записи, отобразятся первые 100 причин и полное число отклонённых строк.

«Состав данных» показывает повторные ID внутри одной валюты и распределение по модулю суммы. Минимум, среднее и максимум учитывают знак. На графиках выбрана одна валюта, по умолчанию самая частая. Неподписанные суммы остаются без валюты. По умолчанию для дат без смещения применяется часовой пояс организации. В карточке операции с известными датой и валютой доступен пересчёт в рубли.

### XML-выписка

Загрузите [те же 53 операции в XML](../frontend/public/finsight-example.xml) либо [выписку с двумя ошибками](../frontend/public/finsight-check.xml). Формат имеет один корневой элемент `transactions` и по одному элементу `transaction` на операцию.

~~~xml
<transactions>
  <transaction>
    <transaction_id>demo-04</transaction_id>
    <date>2025-03-06</date>
    <amount>-5000</amount>
    <currency>JPY</currency>
    <description>Курьер</description>
  </transaction>
</transactions>
~~~

[Код чтения XML](../backend/app/processing/xml_import.py) обрабатывает документ блоками по 65 536 символов. Поддерживаются поля из таблицы выше с именами, допустимыми в XML. Атрибуты, DTD, неизвестные и повторяющиеся поля отклоняются. Для текстового значения используйте `&amp;` вместо одиночного амперсанда.

У CSV номер указывает на первую строку записи в файле с учётом заголовка. В XML номер означает позицию элемента `transaction`, начиная с 1. В примере с ошибками № 7 содержит неверную сумму, у № 8 не существует даты 29 февраля 2025 года. Шесть остальных операций доступны для поиска и экспорта. Ошибка закрывающего тега отменяет импорт всей выписки.

## Какие данные должны получиться в примере

В рублёвом CSV поступления равны 892 600 ₽, расходы 407 770,65 ₽, разница 484 829,35 ₽. С 9 по 12 ноября 2026 года включительно восемь операций. Метка 1 в этом периоде оставляет «Покупку станка». Кнопка в строке раскрывает исходный ID и номер записи. Экспорт учитывает фильтры на всех страницах.

Для воспроизводимого примера обучения в «Как подготовить CSV или XML» есть два файла — [480 строк](../frontend/public/finsight-ml-train.csv) и [240 строк](../frontend/public/finsight-ml-test.csv). Они относятся к разным периодам и содержат 64 и 36 положительных меток соответственно.

В «ML-экспериментах» доступны три модели. В истории видны последние 20 запусков. Прямая ссылка позволяет открыть более ранний результат. Ссылка из проверки на другом файле ведёт к исходной модели. Выгрузка прогнозов создаётся на экране эксперимента. «Отчёты» содержит операции, сводку по категориям и историю последних двадцати выгрузок, включая прогнозы.

В [useRequest.ts](../frontend/src/shared/api/useRequest.ts) есть загрузка, обработка ошибки, отмена запроса и повторный опрос незавершённых заданий. [httpClient.ts](../frontend/src/shared/api/httpClient.ts) объединяет обновления токенов при одновременных ответах 401 и обрабатывает JSON и CSV. Подробный жизненный цикл задач описан в [WORKER.md](WORKER.md).
