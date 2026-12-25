import { test, beforeEach } from "node:test";
import assert from "node:assert/strict";
import { vite } from "./vite.mjs";

const datasets = await vite.ssrLoadModule("/src/features/dataset/details/datasetDetails.api.ts");
const { getDatasetList } = await vite.ssrLoadModule("/src/features/dataset/list/datasetList.api.ts");
const members = await vite.ssrLoadModule("/src/features/organization/members/members.api.ts");
const settings = await vite.ssrLoadModule("/src/features/organization/settings/settings.api.ts");
const { getOrganizationList } = await vite.ssrLoadModule("/src/features/organization/list/organizationList.api.ts");
const { getAnalytics } = await vite.ssrLoadModule("/src/features/analytics/summary/analytics.api.ts");
const transactions = await vite.ssrLoadModule("/src/features/transactions/list/transactionList.api.ts");
const reports = await vite.ssrLoadModule("/src/features/reports/export/report.api.ts");
const experiments = await vite.ssrLoadModule("/src/features/experiments/run/experiment.api.ts");

const signal = new AbortController().signal;
const org = "/api/organizations/7";
const dataset = org + "/datasets/23";
const requests = [];

beforeEach(t => {
  globalThis.localStorage = globalThis.sessionStorage = { getItem: () => null };
  requests.length = 0;
  t.mock.method(globalThis, "fetch", async (url, options) => {
    if (!options.method) assert.equal(options.signal, signal);
    requests.push([options.method ?? "GET", url, options.body && JSON.parse(options.body)]);
    return Response.json([]);
  });
});

test("Чтение и изменение организации используют выбранный ID, журнал загружается отдельно", async () => {
  const input = { name: "Бюро", base_currency: "EUR", timezone: "Europe/Moscow" };
  await getOrganizationList(signal);
  await settings.saveOrganization(7, input);
  await settings.getEvents(7, signal);
  assert.deepEqual(requests, [
    ["GET", "/api/organizations", undefined],
    ["PATCH", org, input],
    ["GET", org + "/events", undefined],
  ]);
});

test("Добавление, смена роли и исключение участника используют разные методы и тела", async () => {
  const member = { user_id: 42, role: "viewer" };
  await members.getMembers(7, signal);
  await members.addMember(7, member);
  await members.changeMember(7, 42, "analyst");
  await members.changeMember(7, 42, null);
  assert.deepEqual(requests, [
    ["GET", org + "/members", undefined],
    ["POST", org + "/members", member],
    ["PATCH", org + "/members/42", { role: "analyst" }],
    ["DELETE", org + "/members/42", undefined],
  ]);
});

test("Архив запрашивается отдельно, при восстановлении передаётся archived=false", async () => {
  await getDatasetList(7, signal);
  await datasets.setArchived(7, 23, true);
  await getDatasetList(7, signal, true);
  await datasets.setArchived(7, 23, false);
  assert.deepEqual(requests, [
    ["GET", org + "/datasets/list/", undefined],
    ["PATCH", dataset + "/archive", { archived: true }],
    ["GET", org + "/datasets/list/?archived=true", undefined],
    ["PATCH", dataset + "/archive", { archived: false }],
  ]);
});

test("Повторный импорт, ошибки и профиль относятся к одному датасету", async () => {
  await datasets.processDataset(7, 23);
  await datasets.getDataset(7, 23, signal);
  await datasets.getImportIssues(7, 23, signal);
  await datasets.getDatasetProfile(7, 23, signal);
  assert.deepEqual(requests, [
    ["POST", dataset + "/process", undefined],
    ["GET", dataset, undefined],
    ["GET", dataset + "/issues", undefined],
    ["GET", dataset + "/profile", undefined],
  ]);
});

test("Фильтры передаются в аналитику и операции без потери кодирования и нулевой метки", async () => {
  const query = new URLSearchParams({ q: "A & Б", currency: "none", source_label: "0" }).toString();
  await transactions.getTransactions(7, 23, query, signal);
  await getAnalytics(7, 23, query, signal);
  assert.deepEqual(requests.map(request => request[1]), [
    dataset + "/transactions?" + query, dataset + "/analytics?" + query,
  ]);
});

test("Пересчёт использует ID операции внутри датасета", async () => {
  const conversion = { currency: "JPY", nominal: 100, amount_rub: "25.0567" };
  globalThis.fetch.mock.mockImplementation(async url => {
    assert.equal(url, dataset + "/transactions/154/conversion");
    return Response.json(conversion);
  });
  assert.deepEqual(await transactions.convertAmount(7, 23, 154), conversion);
});

test("Страница прогнозов сохраняет фильтры, у отчёта и эксперимента разные ID", async () => {
  const query = "predicted_label=0&page=2";
  await experiments.getExperimentOptions(7, 23, signal);
  await experiments.getPredictions(7, 23, 12, query, signal);
  await reports.getReports(7, 23, signal);
  await reports.getReport(7, 23, 15, signal);
  assert.deepEqual(requests.map(request => request[1]), [
    dataset + "/experiments/options", dataset + "/experiments/12/predictions?" + query,
    dataset + "/reports", dataset + "/reports/15",
  ]);
});

test("При переходе по старой ссылке ошибка доступа к эксперименту не скрывается", async () => {
  globalThis.fetch.mock.mockImplementation(async url => url.endsWith("/12")
    ? new Response(null, { status: 403 }) : Response.json([{ id: 98 }]));
  assert.deepEqual(await experiments.getExperiments(7, 23, signal, 98), [{ id: 98 }]);
  await assert.rejects(experiments.getExperiments(7, 23, signal, 12), { status: 403 });
});
