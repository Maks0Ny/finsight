"""Проверка отдельного тестового интерфейса в Chrome. FINSIGHT_UI_URL должен вести на тестовый API."""

import os
import re
from pathlib import Path
from urllib.parse import urlparse
from uuid import uuid4

import pytest

playwright = pytest.importorskip("playwright.sync_api")
PUBLIC = Path(__file__).resolve().parents[1] / "frontend" / "public"


@pytest.fixture
def page(request):
    url = os.getenv("FINSIGHT_UI_URL")
    if not url:
        pytest.skip("Укажите FINSIGHT_UI_URL тестового сайта")
    assert urlparse(url).port != 5173, "Для проверки используйте отдельный тестовый интерфейс"
    with playwright.sync_playwright() as pw:
        browser = pw.chromium.launch(channel=os.getenv("FINSIGHT_BROWSER", "chrome"), headless=True)
        mobile = getattr(request, "param", False)
        size = {"width": 390, "height": 844} if mobile else {"width": 1440, "height": 940}
        context = browser.new_context(base_url=url, viewport=size, is_mobile=mobile, has_touch=mobile)
        context.set_default_timeout(15000)
        page = context.new_page()
        errors = []
        context.on("weberror", lambda event: errors.append(str(event.error)))
        # React сообщает о конфликтах ключей в консоли. В сценарии ниже
        # отдельно проверяется ожидаемый ответ 404 для старой ссылки.
        context.on("console", lambda message: errors.append(message.text)
                if message.type == "error" and not message.text.startswith("Failed to load resource:") else None)
        page.on("dialog", lambda dialog: dialog.accept())
        yield page
        context.close()
        browser.close()
        assert not errors


def snapshot(page, name, widths=(390, 1440)):
    folder = os.getenv("FINSIGHT_SCREENSHOTS")
    for width in widths:
        page.set_viewport_size({"width": width, "height": 844 if width < 800 else 940})
        page.wait_for_function("() => document.documentElement.scrollWidth <= window.innerWidth + 1", timeout=2500)
        if folder:
            page.evaluate("window.scrollTo(0,0)")
            page.screenshot(path=Path(folder) / f"{name}-{width}.png", full_page=True)


@pytest.fixture
def account(page):
    key = uuid4().hex[:12]
    email, password = f"browser-{key}@example.org", uuid4().hex
    created = page.request.post("/api/users/create", data={
        "name": "Анна", "second_name": "Тест", "email": email, "password": password,
    })
    assert created.status == 201
    return key, email, password


def test_login_returns_to_requested_page_and_logout_signs_out_both_tabs(page, account):
    _, email, password = account
    page.goto("/profile?source=link")
    page.wait_for_url("**/login")
    page.get_by_label("Рабочая почта").fill(email)
    page.get_by_label("Пароль", exact=True).fill("wrong-password")
    page.get_by_role("button", name="Войти", exact=True).click()
    playwright.expect(page.get_by_role("alert")).to_have_text("Неверная почта или пароль")

    page.get_by_label("Пароль", exact=True).fill(password)
    page.get_by_label("Запомнить меня").check()
    page.get_by_role("button", name="Войти", exact=True).click()
    page.wait_for_url("**/profile?source=link")
    page.get_by_role("main").get_by_text(email, exact=True).wait_for()
    second = page.context.new_page()
    second.goto("/profile")
    second.get_by_role("main").get_by_text(email, exact=True).wait_for()

    page.get_by_role("button", name="Меню пользователя").click()
    page.get_by_role("button", name="Выйти", exact=True).click()
    page.wait_for_url("**/login")
    second.wait_for_url("**/login")
    second.goto("/profile")
    second.wait_for_url("**/login")
    second.close()


def test_invalid_file_search_and_organization_switch(page, account):
    key, email, password = account
    page.goto("/login")
    page.get_by_label("Рабочая почта").fill(email)
    page.get_by_label("Пароль", exact=True).fill(password)
    page.get_by_role("button", name="Войти", exact=True).click()
    page.get_by_role("heading", name="Создайте первую организацию").wait_for()
    for slug, name in [("first", "Студия"), ("second", "Мастерская")]:
        page.goto("/organizations/create")
        page.locator("main input[name=name]").fill(name)
        page.locator("main input[name=slug]").fill(f"{slug}-{key}")
        page.locator("main form button[type=submit]").click()
        page.wait_for_url("**/dashboard")
        page.get_by_role("button", name=f"Организация, {name}").wait_for()

    page.goto("/datasets")
    page.get_by_role("heading", name="Датасетов пока нет").wait_for()
    page.route("**/datasets/list/", lambda route: route.fulfill(status=503, json={}), times=1)
    page.get_by_role("button", name="Обновить датасеты").click()
    playwright.expect(page.get_by_role("alert")).to_have_text("Сервер временно недоступен")
    page.get_by_role("button", name="Повторить", exact=True).click()
    page.get_by_role("heading", name="Датасетов пока нет").wait_for()

    file = page.locator("input[type=file]")
    submit = page.get_by_role("button", name="Загрузить датасет")
    file.set_input_files({"name": "empty.csv", "mimeType": "text/csv", "buffer": b""})
    playwright.expect(submit).to_be_disabled()
    page.get_by_text("Выбранный файл пуст").wait_for()
    page.get_by_role("button", name="Убрать файл").click()
    playwright.expect(page.get_by_label("Название датасета", exact=True)).to_have_value("")
    file.set_input_files({"name": "mistake.csv", "mimeType": "text/csv", "buffer": b"date\n2025-01-01\n"})
    submit.click()
    page.get_by_role("link", name="Открыть датасет").click()
    page.get_by_text("Нет столбца с суммой", exact=False).wait_for()
    page.get_by_role("link", name="Загрузить исправленный файл").click()

    page.get_by_role("button", name="Поиск по датасетам").click()
    search = page.get_by_label("Название датасета или файла")
    search.fill("  MISTAKE  ")
    search.press("Enter")
    playwright.expect(page.get_by_label("Поиск датасета")).to_have_value("MISTAKE")
    page.get_by_label("Статус датасета").select_option("ready")
    page.get_by_role("heading", name="Совпадений нет").wait_for()
    page.get_by_role("button", name="Сбросить фильтры").click()
    playwright.expect(page.get_by_label("Поиск датасета")).to_have_value("")
    page.get_by_role("link", name="mistake", exact=True).click()
    page.get_by_role("heading", name="mistake", exact=True).wait_for()
    page.get_by_role("button", name="Организация, Мастерская").click()
    page.get_by_role("button", name="Студия").click()
    page.wait_for_url("**/datasets")
    page.get_by_role("heading", name="Датасетов пока нет").wait_for()
    page.reload()
    page.get_by_role("button", name="Организация, Студия").wait_for()
    page.get_by_role("heading", name="Датасетов пока нет").wait_for()


def test_about_continuous_rotation(page):
    # Даже если в старой версии пользователь остановил вращение, все 9 картинок движутся.
    page.add_init_script("localStorage.setItem('orbit-paused', 'true')")
    for preference in ["reduce", "no-preference"]:
        page.emulate_media(reduced_motion=preference)
        page.goto("/about")
        page.locator("img[alt=Codex]").wait_for()
        icons = page.locator('img[alt]:not([alt=""])')
        assert icons.count() == 9
        assert page.get_by_role("button").count() == 1
        assert page.get_by_role("button", name="Вернуться в FinSight").is_visible()
        assert icons.evaluate_all("""items => items.every(img => {
          return [img.parentElement, img].every(el => {
            const style = getComputedStyle(el);
            return style.animationPlayState === "running" && style.animationIterationCount === "infinite";
          });
        })""")
        positions = "items => items.map(el => getComputedStyle(el.parentElement).transform)"
        before = icons.evaluate_all(positions)
        page.wait_for_timeout(250)
        assert all(a != b for a, b in zip(before, icons.evaluate_all(positions)))
        snapshot(page, "about", (320, 390, 1440))
        page.set_viewport_size({"width": 844, "height": 390})
        # На телефоне в альбомном положении картинки должны помещаться в окно.
        assert icons.evaluate_all("""items => items.every(el => {
          const r = el.getBoundingClientRect();
          return r.top >= -1 && r.left >= -1 && r.right <= innerWidth + 1 && r.bottom <= innerHeight + 1;
        })""")


@pytest.mark.parametrize("page", [True], indirect=True)
def test_mobile_touch_navigation_and_upload(page, account):
    """Мобильный режим Chrome. Проходим основной путь касаниями."""
    key, email, password = account
    page.goto("/login")
    page.get_by_role("link", name="Политика конфиденциальности").tap()
    page.get_by_role("heading", name="Профиль и вход").wait_for()
    assert "[ЗАПОЛНИТЬ]" not in page.locator("main").inner_text()
    snapshot(page, "privacy", (320, 390))
    page.get_by_role("link", name="Вернуться в FinSight").tap()
    page.wait_for_url("**/login")
    page.locator("input[name=email]").fill(email)
    page.locator("input[name=password]").fill(password)
    page.get_by_role("button", name="Войти", exact=True).tap()
    page.get_by_role("link", name="Создать организацию", exact=True).first.tap()
    page.locator("main input[name=name]").fill("Мастерская")
    page.locator("main input[name=slug]").fill("mobile-" + key)
    page.locator("main form button[type=submit]").tap()
    page.wait_for_url("**/dashboard")
    page.get_by_role("button", name="Открыть навигацию").tap()
    page.get_by_role("navigation", name="Основная навигация").get_by_text("Датасеты").tap()
    page.locator("input[type=file]").set_input_files(PUBLIC / "finsight-example.xml")
    page.get_by_role("button", name="Загрузить датасет").tap()
    page.get_by_role("link", name="Открыть датасет").tap()
    page.get_by_role("heading", name="Состав данных").wait_for()
    page.get_by_role("main").get_by_role("link", name="Транзакции", exact=True).tap()
    page.get_by_role("button", name="Аренда мастерской").tap()
    page.get_by_text("FS-1001", exact=True).wait_for()
    snapshot(page, "touch", (390,))
    page.get_by_role("button", name="Открыть навигацию").tap()
    page.get_by_role("navigation", name="Дополнительная навигация").get_by_text("Настройки").tap()
    page.get_by_role("button", name="Светлая", exact=True).tap()
    page.reload()
    page.get_by_role("heading", name="Оформление").wait_for()
    assert page.locator("html").get_attribute("data-theme") == "light"


def test_account_to_predictions_reports_and_team(page):
    key = uuid4().hex[:12]
    email = f"ui-{key}@example.org"
    password = uuid4().hex
    page.goto("/register")
    for field, value in {
        "second_name": "Иванова", "name": "Мария", "email": email,
        "password": password, "confirm_password": password,
    }.items():
        page.locator(f'input[name="{field}"]').fill(value)
    page.locator('[name="terms"]').check()
    page.locator("form button[type=submit]").click()
    page.wait_for_url("**/login")
    assert page.locator("[name=email]").input_value() == email
    page.locator("[name=password]").fill(password)
    page.get_by_role("button", name="Войти", exact=True).click()
    page.get_by_role("link", name="Создать организацию", exact=True).first.click()
    page.locator("main input[name=name]").fill("Мастерская")
    page.locator("main input[name=slug]").fill("studio-" + key)
    page.locator("main form button[type=submit]").click()
    page.wait_for_url("**/dashboard")
    page.locator('header a[href="/about"]').first.click()
    page.get_by_role("heading", name="Maksim Asandi").wait_for()
    page.keyboard.press("Escape")
    page.wait_for_url("**/dashboard")
    page.goto("/datasets")
    page.get_by_role("heading", name="Загрузка CSV и XML").wait_for()
    snapshot(page, "upload", (320, 390, 1440))
    with page.expect_download() as downloaded:
        page.get_by_role("link", name="Пример XML", exact=True).click()
    assert downloaded.value.path().read_bytes() == (PUBLIC / "finsight-example.xml").read_bytes()
    page.locator("input[type=file]").set_input_files(PUBLIC / "finsight-example.csv")
    page.get_by_role("button", name="Загрузить датасет").click()
    page.get_by_role("link", name="Открыть датасет").click()
    page.get_by_role("heading", name="Состав данных").wait_for()
    source = page.url.rsplit("/", 1)[1]
    snapshot(page, "dataset")
    page.goto("/datasets")
    page.locator("input[type=file]").set_input_files(PUBLIC / "finsight-check.xml")
    assert page.locator("input[name=dataset_name]").input_value() == "finsight-check"
    page.get_by_role("button", name="Загрузить датасет").click()
    page.get_by_role("link", name="Открыть датасет").click()
    page.get_by_role("heading", name="Состав данных").wait_for()
    target = page.url.rsplit("/", 1)[1]
    assert target != source
    page.get_by_text("Операция 7", exact=True).wait_for()
    page.get_by_text("Операция 8", exact=True).wait_for()
    snapshot(page, "xml", (320, 390, 1440))
    page.get_by_label("Валюта профиля").select_option(label="USD")
    page.get_by_text(re.compile(r"^2 .* · USD$")).wait_for()
    page.get_by_label("Валюта профиля").select_option(label="JPY")
    page.get_by_text(re.compile(r"^1 .* · JPY$")).wait_for()
    page.goto(f"/transactions?dataset={target}&row_number=1")
    page.get_by_role("button", name="Платёж клиента").click()
    page.get_by_text("demo-01", exact=True).wait_for()
    playwright.expect(page.locator("main tbody tr")).to_have_count(2)
    if os.getenv("FINSIGHT_LIVE_RATES") == "1":
        page.goto(f"/transactions?dataset={target}&row_number=4")
        page.get_by_role("button", name="Курьер").click()
        page.get_by_role("button", name="Пересчитать в рубли по курсу ЦБ").click()
        page.get_by_role("link", name="Курс Банка России").wait_for()
        page.get_by_text("100 JPY", exact=False).wait_for()
        snapshot(page, "currency", (390, 1440))

    page.goto(f"/transactions?dataset={source}")
    page.get_by_label("Строк на странице").select_option("10")
    playwright.expect(page.locator("main tbody tr")).to_have_count(10)
    page.get_by_role("button", name="Следующая страница").click()
    page.get_by_text("11–20 из 53").wait_for()
    page.get_by_role("button", name="Фильтры", exact=True).click()
    page.locator("[name=amount_min]").fill("0")
    page.locator("[name=amount_max]").fill("-80000")
    page.get_by_role("button", name="Применить").click()
    page.get_by_text("Сумма «от» не может превышать сумму «до»").wait_for()
    playwright.expect(page.get_by_role("button", name="Экспорт CSV")).to_be_disabled()
    page.locator("[name=amount_min]").fill("-90000")
    page.get_by_role("button", name="Применить").click()
    page.get_by_role("button", name="Покупка станка").wait_for()
    playwright.expect(page.locator("main tbody tr")).to_have_count(1)
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Экспорт CSV").click()
    assert len(downloaded.value.path().read_text(encoding="utf-8-sig").splitlines()) == 2
    snapshot(page, "transactions", (320, 390, 900, 1440))

    page.goto(f"/experiments?dataset={source}")
    for kind in ("linear_regression", "logistic_regression", "decision_tree"):
        page.get_by_role("combobox", name="Модель", exact=True).select_option(kind)
        assert page.locator("main fieldset").locator(":invalid").count() == 0
        with page.expect_response(lambda r: r.request.method == "POST" and r.url.endswith("/experiments")) as result:
            page.get_by_role("button", name="Запустить", exact=True).click()
        job = result.value.json()
        page.wait_for_url(f"**/experiments?dataset={source}&experiment={job['id']}")
        page.get_by_role("heading", name=f"№ {job['id']}").first.wait_for()
        page.get_by_text("Почему", exact=True).first.click()
        page.get_by_text("Как получен результат", exact=True).click()
        if kind != "linear_regression":
            page.get_by_text("Точность срабатываний", exact=True).wait_for()
        snapshot(page, kind, (320, 390, 900, 1440))
    page.locator('[name=sample]').select_option("test")
    page.get_by_role("button", name="Применить", exact=True).click()
    page.get_by_text("Операций · 11", exact=False).wait_for()
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Скачать прогнозы").click()
    assert len(downloaded.value.path().read_text(encoding="utf-8-sig").splitlines()) == 12
    page.locator('[name=target]').select_option(target)
    page.get_by_role("button", name="Применить модель").click()
    page.get_by_text("В этом файле нет исходных меток", exact=False).wait_for()
    page.get_by_text("Почему", exact=True).first.wait_for()
    page.get_by_role("link", name=f"модель № {job['id']}").click()
    page.wait_for_url(f"**/experiments?dataset={source}&experiment={job['id']}")
    page.get_by_role("heading", name=f"№ {job['id']}").first.wait_for()
    page.goto(f"/experiments?dataset={source}&experiment=987654321")
    page.get_by_role("heading", name="Такого эксперимента нет в этом датасете").wait_for()

    page.goto(f"/reports?dataset={source}")
    page.get_by_text("Сводка по категориям", exact=True).first.click()
    with page.expect_download() as downloaded:
        page.get_by_role("button", name="Скачать CSV").click()
    assert len(downloaded.value.path().read_text(encoding="utf-8-sig").splitlines()) > 1
    playwright.expect(page.locator("main tbody tr")).to_have_count(3)
    snapshot(page, "reports", (320, 390, 1440))
    with page.expect_download():
        page.locator("tbody button").first.click()

    page.goto("/settings")
    page.get_by_role("button", name="Светлая", exact=True).click()
    page.locator('input[name=name]').fill("Новая мастерская")
    page.get_by_role("button", name="Сохранить организацию").click()
    page.get_by_text("Изменения сохранены").wait_for()
    page.reload()
    page.get_by_role("heading", name="Журнал действий").wait_for()
    assert page.locator("html").get_attribute("data-theme") == "light"
    assert page.locator("input[name=name]").input_value() == "Новая мастерская"
    snapshot(page, "settings", (320, 390, 1440))

    # Вторая тестовая учётная запись нужна для проверки смены роли и отзыва доступа.
    member = page.request.post("/api/users/create", data={
        "name": "Илья", "second_name": "Соколов", "email": f"member-{key}@example.org", "password": uuid4().hex,
    }).json()
    page.goto("/team")
    page.get_by_role("button", name="Добавить участника").click()
    page.locator("input[name=user_id]").fill(str(member["id"]))
    page.locator("select[name=role]").select_option("viewer")
    page.locator("main form button[type=submit]").click()
    role = page.get_by_label("Роль · Илья Соколов")
    role.select_option("analyst")
    playwright.expect(role).to_have_value("analyst")
    snapshot(page, "team", (320, 390, 1440))
    page.get_by_role("button", name="Исключить").click()
    page.get_by_text("Доступ закрыт", exact=False).wait_for()

    page.goto(f"/datasets/{target}")
    page.get_by_role("button", name="В архив").click()
    page.get_by_role("button", name="Открыть архив").click()
    page.get_by_role("button", name="Восстановить").click()
    page.get_by_text("Архив пуст", exact=True).wait_for()
    for path, label in [("dashboard", "Последние операции"), ("analytics", "Состав выборки")]:
        page.goto(f"/{path}?dataset={source}")
        page.get_by_role("heading", name=label).wait_for()
        snapshot(page, path, (320, 390, 900, 1440))

    chart = page.get_by_role("slider", name="Движение средств по датам")
    chart.press("End")
    playwright.expect(chart).to_have_attribute("aria-valuenow", chart.get_attribute("aria-valuemax"))
    chart.press("Home")
    playwright.expect(chart).to_have_attribute("aria-valuenow", "0")
    page.get_by_label("Дата от").fill("2025-01-01")
    page.get_by_label("Дата до").fill("2025-01-02")
    page.get_by_role("button", name="Применить").click()
    page.get_by_role("heading", name="За этот период операций нет").wait_for()
    page.get_by_role("button", name="За весь период").click()
    page.get_by_role("link", name="Только отмеченные").click()
    playwright.expect(page.locator("main tbody tr")).to_have_count(2)

    page.goto("/profile")
    page.locator("input[name=name]").fill("Полина")
    page.get_by_role("button", name="Сохранить профиль").click()
    page.get_by_text("Данные обновлены").wait_for()
    page.reload()
    playwright.expect(page.locator("input[name=name]")).to_have_value("Полина")
    snapshot(page, "profile", (320, 390, 1440))
    page.locator("input[name=current_password]").fill(password)
    updated = uuid4().hex
    change_password = page.get_by_role("button", name="Изменить пароль")
    page.locator("input[name=new_password]").fill(password)
    page.locator("input[name=confirm]").fill(password)
    change_password.click()
    page.get_by_text("Новый пароль должен отличаться от текущего").wait_for()
    page.locator("input[name=new_password]").fill(updated)
    change_password.click()
    page.get_by_text("Новые пароли не совпадают").wait_for()
    page.locator("input[name=confirm]").fill(updated)
    change_password.click()
    page.get_by_text("Пароль изменён", exact=False).wait_for()
    page.locator("input[name=password]").fill(updated)
    page.get_by_role("button", name="Войти", exact=True).click()
    page.get_by_role("heading", name="Последние операции").wait_for()
