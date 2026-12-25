import test from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter } from "react-router";
import { vite } from "./vite.mjs";

const { Pagination } = await vite.ssrLoadModule("/src/shared/ui/Pagination/Pagination.tsx");
const { LoadState } = await vite.ssrLoadModule("/src/shared/ui/LoadState/LoadState.tsx");
const { SummaryCards } = await vite.ssrLoadModule("/src/features/analytics/summary/SummaryCards.tsx");
const { CashFlowChart } = await vite.ssrLoadModule("/src/features/analytics/summary/CashFlowChart.tsx");
const { CategoryChart } = await vite.ssrLoadModule("/src/features/analytics/summary/CategoryChart.tsx");
const { TransactionTable } = await vite.ssrLoadModule("/src/features/transactions/list/TransactionTable.tsx");
const { TransactionFilters } = await vite.ssrLoadModule("/src/features/transactions/filters/TransactionFilters.tsx");
const { ExperimentMetrics } = await vite.ssrLoadModule("/src/features/experiments/run/ExperimentMetrics.tsx");
const { ExperimentForm } = await vite.ssrLoadModule("/src/features/experiments/run/ExperimentForm.tsx");
const { Predictions } = await vite.ssrLoadModule("/src/features/experiments/run/Predictions.tsx");
const { ApplyExperiment } = await vite.ssrLoadModule("/src/features/experiments/run/ApplyExperiment.tsx");

function render(component, props) {
  return renderToStaticMarkup(createElement(component, props));
}

test("Пагинация скрыта на одной странице, последняя страница ограничена числом записей", () => {
  assert.equal(render(Pagination, { total: 10, page: 1, pageSize: 10 }), "");
  const last = render(Pagination, { total: 23, page: 3, pageSize: 10 });
  assert.match(last, /21–23 из 23/);
  assert.match(last, /<button[^>]*disabled[^>]*aria-label="Следующая страница"/);
  assert.doesNotMatch(last, /<input/);
  const many = render(Pagination, { total: 71, page: 1, pageSize: 10 });
  assert.match(many, /<button[^>]*disabled[^>]*aria-label="Предыдущая страница"/);
  assert.match(many, /<input[^>]*max="8"/);
});

test("Повтор загрузки предлагается только при ошибке", () => {
  const loading = render(LoadState, { error: "", message: "Проверяем файл" });
  assert.match(loading, /role="status">Проверяем файл/);
  assert.doesNotMatch(loading, /Повторить/);
  const failure = render(LoadState, { error: "Нет связи" });
  assert.match(failure, /role="alert">Нет связи/);
  assert.match(failure, /Повторить/);
});

test("Сводка различает несколько валют и суммы без кода валюты", () => {
  const mixed = { total: 2, mixed: true, currency: null, income: null, expense: null, balance: null };
  const html = render(SummaryCards, { summary: mixed });
  assert.match(html, /несколько валют/);
  assert.equal(html.match(/>—<\/strong>/g)?.length, 3);
  const summary = { ...mixed, mixed: false, income: "1", expense: "1.2345", balance: "-0.2345" };
  const noCurrency = render(SummaryCards, { summary });
  assert.match(noCurrency, /без пересчёта/);
  assert.match(noCurrency, /-0,2345/);
  assert.doesNotMatch(noCurrency, /₽/);
});

test("График не строится без дат, единственная нулевая точка не вызывает деления на ноль", () => {
  const data = { interval: "day", summary: { total: 3, dated: 1 }, timeline: [] };
  assert.match(render(CashFlowChart, { data }), /нужны операции с датой/);
  data.timeline.push({ date: "2025-01-01", income: "0", expense: "0" });
  const html = render(CashFlowChart, { data });
  assert.match(html, /Без даты · 2/);
  assert.match(html, /aria-valuemax="0"/);
  assert.doesNotMatch(html, /NaN|Infinity/);
});

test("Переход в категорию сохраняет фильтры и кодирует название в ссылке", () => {
  const filters = new URLSearchParams("date_from=2025-01-01");
  const data = {
    summary: { income: "40", expense: "60", currency: null },
    categories: [{ category: "Кино & книги", volume: "40" }, { category: null, volume: "60" }],
  };
  const chart = createElement(CategoryChart, { data, datasetId: 13, filters });
  const html = renderToStaticMarkup(createElement(MemoryRouter, null, chart));
  const href = html.match(/href="([^"]+)"/)[1].replaceAll("&amp;", "&");
  const url = new URL(href, "http://localhost");
  assert.equal(url.pathname, "/transactions");
  assert.deepEqual(Object.fromEntries(url.searchParams), {
    date_from: "2025-01-01", dataset: "13", currency: "none", category: "Кино & книги",
  });
  assert.match(html, /40%/);
  assert.match(html, /Без категории/);
  assert.equal(filters.toString(), "date_from=2025-01-01");
});

test("Таблица различает метки 0 и 1 и сохраняет номер строки без описания", () => {
  assert.match(render(TransactionTable, { transactions: [] }), /операций нет/);
  const transactions = [
    { id: 1, description: "A & Б", source_label: 1, amount: "0.0001", currency: null },
    { id: 2, source_row_number: 12, source_label: 0, amount: "-2.50", currency: null },
  ];
  const html = render(TransactionTable, { transactions });
  assert.match(html, /A &amp; Б/);
  assert.match(html, /Строка 12/);
  assert.match(html, /Отмечена в файле/);
  assert.match(html, />Нет<\/td>/);
  assert.match(html, /\+0,0001/);
  assert.match(html, /-2,5/);
});

test("Фильтры восстанавливают категорию вне списка, нулевую метку и отсутствие валюты", () => {
  const filters = new URLSearchParams("category=Книги&currency=none&source_label=0&amount_min=0");
  const html = render(TransactionFilters, { filters, categories: ["Игры"], currencies: ["RUB", null] });
  assert.match(html, /<option selected="">Книги/);
  assert.match(html, /value="none" selected="">Без валюты/);
  assert.match(html, /value="0" selected="">Без отметки/);
  assert.match(html, /name="amount_min"[^>]*value="0"/);
});

test("Линейную регрессию можно запустить начиная с десяти операций одной валюты", () => {
  const profiles = [{ currency: "RUB", rows: 9 }, { currency: "EUR", rows: 20 }];
  const small = render(ExperimentForm, { profiles });
  assert.match(small, /не менее 10 операций одной валюты/);
  assert.match(small, /<button type="submit"[^>]*disabled/);
  profiles[0].rows = 10;
  assert.doesNotMatch(render(ExperimentForm, { profiles }), /<button type="submit"[^>]*disabled/);
  assert.match(render(ExperimentForm, { profiles, isRunning: true }), /<fieldset[^>]*disabled/);
});

test("Одинаковые потери не ломают график, денежные метрики отделены от классификации", () => {
  const experiment = {
    model_type: "linear_regression", currency: "RUB", train_rows: 20, test_rows: 5,
    feature_names: [], hyperparameters: { features: "calendar", epochs: 2, learning_rate: 0.05 },
    loss_history: [1, 1], metrics: { mae: 1.2, rmse: 3, r2: 0.56, baseline_mae: 5, mse: 9 },
  };
  const html = render(ExperimentMetrics, { experiment });
  assert.match(html, /1,2.*₽/);
  assert.match(html, /R².*0,56/);
  assert.match(html, /Изменение функции потерь/);
  assert.doesNotMatch(html, /NaN|Infinity|ROC AUC/);
});

test("Без меток точность не показывается, при редком классе выводится предупреждение", () => {
  const experiment = {
    model_type: "logistic_regression", train_rows: 40, test_rows: 0, decision_threshold: 0.7,
    feature_names: [], hyperparameters: { features: "both", auto_threshold: true, balance_classes: true },
    loss_history: [], metrics: { tp: 3, fn: 1, recall: 0.75, precision: null },
  };
  const unlabelled = render(ExperimentMetrics, { experiment });
  assert.match(unlabelled, /нет исходных меток/);
  assert.doesNotMatch(unlabelled, /ROC AUC|меньше 10/);
  const labelled = render(ExperimentMetrics, { experiment: { ...experiment, test_rows: 10 } });
  assert.match(labelled, /меньше 10/);
  assert.match(labelled, /75\s*%/);
  assert.match(labelled, /0,7 по F1/);
});

test("Для применённой модели нет обучающей выборки, экспорт зависит от роли", () => {
  const experiment = { id: 5, dataset_id: 7, model_type: "decision_tree", hyperparameters: { source_experiment_id: 3 } };
  const viewer = render(Predictions, { experiment, canExport: false });
  assert.doesNotMatch(viewer, /Скачать прогнозы|value="train"/);
  assert.match(viewer, /Оценка от/);
  const original = { ...experiment, model_type: "linear_regression", hyperparameters: {} };
  const analyst = render(Predictions, { experiment: original, canExport: true });
  assert.match(analyst, /Скачать прогнозы/);
  assert.match(analyst, /value="train"/);
  assert.doesNotMatch(analyst, /Оценка от/);
});

test("При применении модели файл обучения исключён из доступных для проверки", () => {
  const experiment = { id: 12, dataset_id: 2 };
  const datasets = [{ id: 2, name: "train.csv" }];
  const choice = createElement(ApplyExperiment, { experiment, datasets });
  const empty = renderToStaticMarkup(createElement(MemoryRouter, null, choice));
  assert.match(empty, /Загрузить ещё один файл/);
  assert.doesNotMatch(empty, /Применить модель/);
  const html = render(ApplyExperiment, { experiment, datasets: [...datasets, { id: 3, name: "test.csv" }] });
  assert.match(html, /value="3">test\.csv/);
  assert.doesNotMatch(html, /train\.csv/);
});
