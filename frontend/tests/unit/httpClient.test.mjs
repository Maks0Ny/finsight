import { after, before, beforeEach, test } from "node:test";
import assert from "node:assert/strict";
import { vite } from "./vite.mjs";

// Используем тот же загрузчик TypeScript, что и при запуске фронтенда.
// Внешний сервер и настоящие учётные данные для этих тестов не нужны.
let tokens, httpClient, uploadDataset, createOrganization, getFilters, downloadReport, requestReport;
let experiments, worker, profile;
const savedFetch = globalThis.fetch;

function storage() {
  const items = new Map();
  return {
    getItem: key => items.get(key) ?? null,
    setItem: (key, value) => items.set(key, value),
    removeItem: key => items.delete(key),
  };
}

before(async () => {
  tokens = await vite.ssrLoadModule("/src/shared/api/authTokens.ts");
  experiments = await vite.ssrLoadModule("/src/features/experiments/run/experiment.api.ts");
  worker = await vite.ssrLoadModule("/src/shared/api/worker.ts");
  profile = await vite.ssrLoadModule("/src/features/profile/current/profile.api.ts");
  ({ httpClient } = await vite.ssrLoadModule("/src/shared/api/httpClient.ts"));
  ({ uploadDataset } = await vite.ssrLoadModule("/src/features/dataset/upload/uploadDataset.api.ts"));
  ({ createOrganization } = await vite.ssrLoadModule("/src/features/organization/create/createOrganization.api.ts"));
  ({ getFilters } = await vite.ssrLoadModule("/src/features/transactions/list/transactionList.api.ts"));
  ({ downloadReport, requestReport } = await vite.ssrLoadModule("/src/features/reports/export/report.api.ts"));
});

beforeEach(() => {
  globalThis.sessionStorage = storage();
  globalThis.localStorage = storage();
});

after(() => {
  globalThis.fetch = savedFetch;
});

test("Запомнить меня переключает хранилище и убирает предыдущие токены", () => {
  tokens.saveAuthTokens({ access_token: "access-1", refresh_token: "refresh-1" }, true);
  assert.equal(localStorage.getItem("access_token"), "access-1");
  tokens.saveAuthTokens({ access_token: "access-2", refresh_token: "refresh-2" }, false);
  assert.equal(localStorage.getItem("refresh_token"), null);
  assert.equal(tokens.getRefreshToken(), "refresh-2");
  tokens.clearAuthTokens();
  assert.equal(tokens.getAccessToken(), null);
  assert.equal(tokens.getRefreshToken(), null);
});

test("Создание организации отправляет POST с JSON, а не запрос списка", async () => {
  const input = { name: "Магазин", slug: "store", base_currency: "RUB", timezone: "Europe/Moscow", language: "ru" };
  globalThis.fetch = async (url, options) => {
    assert.equal(url, "/api/organizations/create");
    assert.equal(options.method, "POST");
    assert.equal(options.headers.get("Content-Type"), "application/json");
    assert.deepEqual(JSON.parse(options.body), input);
    return Response.json({ id: 8, ...input }, { status: 201 });
  };
  assert.equal((await createOrganization(input)).id, 8);
});

test("Загрузка использует выбранную организацию и не задаёт multipart boundary вручную", async () => {
  tokens.saveAuthTokens({ access_token: "test", refresh_token: "refresh" }, false);
  globalThis.fetch = async (url, options) => {
    assert.equal(url, "/api/organizations/42/datasets/upload");
    assert.equal(options.method, "POST");
    assert.equal(options.headers.get("Authorization"), "Bearer test");
    assert.equal(options.headers.has("Content-Type"), false);
    assert.equal(options.body.get("name"), "Июнь");
    assert.equal(options.body.get("file").name, "june.csv");
    return Response.json({ id: 100 }, { status: 201 });
  };
  const file = new File(["amount\n1"], "june.csv");
  const dataset = await uploadDataset({ name: "Июнь", file, organizationId: 42 });
  assert.equal(dataset.id, 100);
});

test("Параллельные ответы 401 используют одну ротацию refresh-токена", async () => {
  tokens.saveAuthTokens({ access_token: "old", refresh_token: "old-refresh" }, true);
  let refreshes = 0;
  globalThis.fetch = async (url, options) => {
    if (url === "/api/auth/refresh") {
      refreshes += 1;
      assert.equal(JSON.parse(options.body).refresh_token, "old-refresh");
      await new Promise(resolve => setImmediate(resolve));
      return Response.json({ access_token: "new", refresh_token: "new-refresh" });
    }
    if (options.headers.get("Authorization") === "Bearer old") return new Response(null, { status: 401 });
    assert.equal(options.headers.get("Authorization"), "Bearer new");
    return Response.json([]);
  };
  await Promise.all([httpClient("/organizations"), httpClient("/users/read_me")]);
  assert.equal(refreshes, 1);
  assert.equal(tokens.getAccessToken(), "new");
  assert.equal(localStorage.getItem("refresh_token"), "new-refresh");
});

test("Ошибка входа не вызывает обновление сессии", async () => {
  tokens.saveAuthTokens({ access_token: "old", refresh_token: "refresh" }, false);
  globalThis.fetch = async (url, options) => {
    assert.equal(url, "/api/auth/login");
    assert.equal(options.headers.has("Authorization"), false);
    return new Response(null, { status: 401 });
  };
  await assert.rejects(httpClient("/auth/login"), { status: 401 });
});

test("Поздний 401 использует уже обновлённую пару того же пользователя", async () => {
  tokens.saveAuthTokens({ access_token: "expired", refresh_token: "valid" }, false);
  let release;
  const slow = new Promise(resolve => { release = resolve; });
  let refreshes = 0;
  globalThis.fetch = async (url, options) => {
    if (url === "/api/auth/refresh") {
      refreshes++;
      return Response.json({ access_token: "updated", refresh_token: "rotated" });
    }
    if (options.headers.get("Authorization") === "Bearer updated") return Response.json([]);
    if (url === "/api/organizations") await slow;
    return new Response(null, { status: 401 });
  };
  const organizations = httpClient("/organizations");
  await httpClient("/users/read_me");
  release();
  await organizations;
  assert.equal(refreshes, 1);
});

test("Старый запрос не отправляется повторно после смены аккаунта", async () => {
  tokens.saveAuthTokens({ access_token: "first", refresh_token: "original" }, true);
  let count = 0;
  globalThis.fetch = async () => {
    count++;
    tokens.clearAuthTokens();
    tokens.saveAuthTokens({ access_token: "second", refresh_token: "another" }, true);
    return new Response(null, { status: 401 });
  };
  await assert.rejects(httpClient("/organizations/create", { method: "POST" }), { status: 401 });
  assert.equal(count, 1);
  assert.equal(tokens.getAccessToken(), "second");
});

test("Выход во время обновления не восстанавливает токены", async () => {
  tokens.saveAuthTokens({ access_token: "leaving", refresh_token: "before" }, false);
  globalThis.fetch = async url => {
    if (url === "/api/auth/refresh") {
      tokens.clearAuthTokens();
      return Response.json({ access_token: "updated", refresh_token: "after" });
    }
    return new Response(null, { status: 401 });
  };
  await assert.rejects(httpClient("/organizations"), { status: 401 });
  assert.equal(tokens.getAccessToken(), null);
});

test("Экспорт сохраняет фильтры без ограничения страницей или сортировкой", async () => {
  const query = new URLSearchParams({
    dataset: "25", page: "3", page_size: "10", sort: "newest",
    category: "Книги и игры", row_number: "45", source_label: "0", currency: "RUB",
  });
  const controller = new AbortController();
  globalThis.fetch = async (url, options) => {
    assert.equal(options.signal, controller.signal);
    if (options.method === "POST") {
      assert.equal(url, "/api/organizations/3/datasets/25/reports");
      assert.deepEqual(JSON.parse(options.body), {
        report_type: "transactions",
        filters: { category: "Книги и игры", row_number: "45", source_label: "0", currency: "RUB" },
      });
      return Response.json({ id: 8, status: "pending" });
    }
    assert.equal(url, "/api/organizations/3/datasets/25/reports/8/download");
    return new Response("ID;Сумма\n1;20", { headers: { "Content-Type": "text/csv" } });
  };
  const job = await requestReport(3, 25, "transactions", getFilters(query), controller.signal);
  const file = await downloadReport(3, 25, job.id, controller.signal);
  assert.equal(await file.text(), "ID;Сумма\n1;20");
});

test("Отклонённый refresh очищает сессию и открывает вход", async () => {
  tokens.saveAuthTokens({ access_token: "expired-access", refresh_token: "expired-refresh" }, true);
  const redirects = [];
  globalThis.window = { location: { replace: url => redirects.push(url) } };
  globalThis.fetch = async () => new Response(null, { status: 401 });
  try {
    await assert.rejects(httpClient("/users/read_me"), { status: 401 });
    assert.equal(tokens.getAccessToken(), null);
    assert.equal(tokens.getRefreshToken(), null);
    assert.deepEqual(redirects, ["/login?expired=1"]);
  } finally {
    delete globalThis.window;
  }
});

test("Запуск модели и применение к другому файлу отправляют разные параметры", async () => {
  const params = { model_type: "logistic_regression", currency: "RUB", auto_threshold: true };
  const path = "/api/organizations/3/datasets/25/experiments";
  globalThis.fetch = async (url, options) => {
    assert.equal(options.method, "POST");
    if (url === path) {
      assert.deepEqual(JSON.parse(options.body), params);
      return Response.json({ id: 8, dataset_id: 25, status: "pending" });
    }
    assert.equal(url, path + "/8/apply");
    assert.deepEqual(JSON.parse(options.body), { dataset_id: 27 });
    return Response.json({ id: 9, dataset_id: 27 });
  };
  const source = await experiments.startExperiment(3, 25, params);
  const target = await experiments.applyExperiment(3, source, 27);
  assert.equal(target.dataset_id, 27);
  assert.equal(source.dataset_id, 25);
});

test("В выгрузке прогнозов остаются порог и выборка, все страницы объединяются", async () => {
  const filters = new URLSearchParams("min_risk=0.65&sample=test&predicted_label=0&page=3&page_size=25");
  globalThis.fetch = async (url, options) => {
    assert.equal(url, "/api/organizations/3/datasets/25/reports");
    assert.deepEqual(JSON.parse(options.body), {
      report_type: "predictions", experiment_id: 8,
      prediction_filters: { min_risk: "0.65", sample: "test", predicted_label: "0" },
    });
    return Response.json({ id: 10, status: "pending" });
  };
  await requestReport(3, 25, "predictions", filters, new AbortController().signal, 8);
  assert.equal(filters.get("page"), "3");
});

test("В суммах сохраняются ноль, знак и четыре десятичных знака", () => {
  const query = new URLSearchParams("dataset=1&amount_min=-14.0001&amount_max=0&q=&page=2");
  assert.deepEqual(Object.fromEntries(getFilters(query)), { amount_min: "-14.0001", amount_max: "0" });
});

test("Опрос нужен только для заданий в очереди и в обработке", async () => {
  globalThis.fetch = async url => {
    assert.equal(url, "/api/health/worker");
    return Response.json({ worker: true, redis: true, queued: 2, max_csv_mb: 200 });
  };
  assert.equal((await worker.getWorkerStatus(new AbortController().signal)).max_csv_mb, 200);
  assert.deepEqual(["pending", "running", "succeeded", "failed"].map(
    status => worker.jobActive({ status }),
  ), [true, true, false, false]);
});

test("Профиль обновляется через PATCH, смена пароля принимает пустой ответ 204", async () => {
  const name = { name: "Инна", second_name: "Тестова", middle_name: null };
  globalThis.fetch = async (url, options) => {
    if (url === "/api/users/read_me") {
      assert.equal(options.method, "PATCH");
      assert.deepEqual(JSON.parse(options.body), name);
      return Response.json(name);
    }
    assert.equal(url, "/api/users/change-password");
    assert.equal(options.method, "POST");
    assert.deepEqual(JSON.parse(options.body), { current_password: "current", new_password: "updated" });
    return new Response(null, { status: 204 });
  };
  assert.deepEqual(await profile.updateProfile(name), name);
  await profile.changePassword("current", "updated");
});

test("Старая ссылка открывает свой эксперимент, отсутствующий номер не подменяется последним", async () => {
  const path = "/api/organizations/3/datasets/25/experiments";
  globalThis.fetch = async url => {
    if (url === path) return Response.json([{ id: 33 }]);
    if (url === path + "/5") return Response.json({ id: 5 });
    assert.equal(url, path + "/99");
    return new Response(null, { status: 404 });
  };
  const signal = new AbortController().signal;
  assert.deepEqual(await experiments.getExperiments(3, 25, signal, 5), [{ id: 33 }, { id: 5 }]);
  assert.deepEqual(await experiments.getExperiments(3, 25, signal, 99), [{ id: 33 }]);
});

test("При временном сбое обновления токены сохраняются, следующий запрос повторяет обновление", async () => {
  tokens.saveAuthTokens({ access_token: "retry", refresh_token: "retry-refresh" }, false);
  let refreshes = 0;
  globalThis.fetch = async (url, options) => {
    if (url === "/api/auth/refresh") {
      if (++refreshes === 1) return new Response(null, { status: 503 });
      return Response.json({ access_token: "after-retry", refresh_token: "rotated" });
    }
    if (options.headers.get("Authorization") === "Bearer retry") return new Response(null, { status: 401 });
    assert.equal(options.headers.get("Authorization"), "Bearer after-retry");
    return Response.json({ id: 5 });
  };
  await assert.rejects(profile.getCurrentUser(), { status: 503 });
  assert.equal(tokens.getRefreshToken(), "retry-refresh");
  assert.deepEqual(await profile.getCurrentUser(), { id: 5 });
  assert.equal(refreshes, 2);
  assert.equal(sessionStorage.getItem("refresh_token"), "rotated");
  assert.equal(tokens.isRemembered(), false);
});

test("Отменённый запрос с ответом 401 не обновляет и не сбрасывает сессию", async () => {
  const controller = new AbortController();
  tokens.saveAuthTokens({ access_token: "cancel", refresh_token: "valid" }, false);
  globalThis.fetch = async (url, { signal }) => {
    assert.equal(url, "/api/users/read_me");
    assert.equal(signal, controller.signal);
    controller.abort();
    return new Response(null, { status: 401 });
  };
  await assert.rejects(profile.getCurrentUser(controller.signal), { status: 401 });
  assert.equal(tokens.getAccessToken(), "cancel");
});

test("Вместо JSON сервер вернул HTML, клиент сообщает об ошибке ответа", async () => {
  globalThis.fetch = async () => new Response("<html>FinSight</html>");
  await assert.rejects(httpClient("/organizations"), { name: "ApiError", status: 502 });
});

test("Ошибку выгрузки клиент читает как JSON и сохраняет подробности", async () => {
  const details = { detail: "Отчёт ещё не готов" };
  globalThis.fetch = async () => Response.json(details, { status: 409 });
  await assert.rejects(downloadReport(1, 2, 3, new AbortController().signal), { status: 409, details });
});

test("Регистрация и вход не передают токен предыдущего пользователя", async () => {
  const { registerUser } = await vite.ssrLoadModule("/src/features/auth/register/register.api.ts");
  const { loginUser } = await vite.ssrLoadModule("/src/features/auth/login/login.api.ts");
  tokens.saveAuthTokens({ access_token: "prior", refresh_token: "prior-refresh" }, true);
  const credentials = { email: "account@example.org", password: "example1" };
  const account = { ...credentials, name: "Анна", second_name: "Смирнова", middle_name: null };
  const requests = [];
  globalThis.fetch = async (url, { method, body, headers }) => {
    assert.equal(headers.has("Authorization"), false);
    requests.push([method, url, JSON.parse(body)]);
    return Response.json({});
  };
  await registerUser(account);
  await loginUser(credentials);
  assert.deepEqual(requests, [
    ["POST", "/api/users/create", account],
    ["POST", "/api/auth/login", credentials],
  ]);
});

test("Выход очищает данные до запроса, даже если сервер недоступен", async () => {
  const { logoutUser } = await vite.ssrLoadModule("/src/features/auth/logout/logout.api.ts");
  tokens.saveAuthTokens({ access_token: "leaving-user", refresh_token: "last-refresh" }, true);
  localStorage.setItem("selected_organization_id", "7");
  globalThis.fetch = async (url, options) => {
    assert.equal(url, "/api/auth/logout");
    assert.equal(options.method, "POST");
    assert.deepEqual(JSON.parse(options.body), { refresh_token: "last-refresh" });
    assert.equal(tokens.getAccessToken(), null);
    assert.equal(tokens.getRefreshToken(), null);
    assert.equal(localStorage.getItem("selected_organization_id"), null);
    throw new TypeError("offline");
  };
  await assert.rejects(logoutUser(), /offline/);
  await logoutUser();
});

test("Повторный 401 после обновления сессии не запускает ещё одно обновление", async t => {
  tokens.saveAuthTokens({ access_token: "stale", refresh_token: "once" }, false);
  const redirects = [];
  globalThis.window = { location: { replace: url => redirects.push(url) } };
  t.after(() => { delete globalThis.window; });
  const requests = [];
  globalThis.fetch = async url => {
    requests.push(url);
    assert.ok(requests.length <= 3, "Цикл запросов после 401");
    if (url === "/api/auth/refresh") return Response.json({ access_token: "rejected", refresh_token: "twice" });
    return new Response(null, { status: 401 });
  };
  await assert.rejects(profile.getCurrentUser(), { status: 401 });
  assert.deepEqual(requests, ["/api/users/read_me", "/api/auth/refresh", "/api/users/read_me"]);
  assert.equal(tokens.getAccessToken(), null);
  assert.deepEqual(redirects, ["/login?expired=1"]);
});
