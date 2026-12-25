import test from "node:test";
import assert from "node:assert/strict";
import { createElement } from "react";
import { renderToStaticMarkup } from "react-dom/server";
import { MemoryRouter, Route, Routes } from "react-router";
import { vite } from "./vite.mjs";

const { OrganizationContext } = await vite.ssrLoadModule("/src/features/organization/context/OrganizationContext.ts");
const { OrganizationLayout } = await vite.ssrLoadModule("/src/pages/app/layout/AppLayout.tsx");
const { TeamPage } = await vite.ssrLoadModule("/src/pages/team/TeamPage.tsx");
const { DatasetPage } = await vite.ssrLoadModule("/src/pages/dataset/DatasetPage.tsx");
const { ReportsPage } = await vite.ssrLoadModule("/src/pages/reports/ReportsPage.tsx");

const organization = { id: 7, name: "Мастерская", status: "active", timezone: "UTC" };
const members = [
  { user_id: 12, name: "Анна", second_name: "Иванова", role: "owner", joined_at: null },
  { user_id: 51, name: "Ольга", second_name: "Серова", role: "viewer", joined_at: null },
];

function renderPage(page, context) {
  const value = { selectedOrganization: organization, members, ...context };
  const route = createElement(Route, { element: createElement(OrganizationLayout) },
    createElement(Route, { index: true, element: createElement(page) }));
  return renderToStaticMarkup(createElement(OrganizationContext.Provider, { value },
    createElement(MemoryRouter, null, createElement(Routes, null, route))));
}

test("Пока нет активной организации, страница команды не открывается", () => {
  assert.match(renderPage(TeamPage, { isLoading: true }), /Загружаем организации/);
  assert.match(renderPage(TeamPage, { error: "Нет связи" }), /role="alert">Нет связи/);
  assert.match(renderPage(TeamPage, { selectedOrganization: null }), /Создайте первую организацию/);
  const inactive = renderPage(TeamPage, { selectedOrganization: { ...organization, status: "inactive" } });
  assert.match(inactive, /Организация неактивна/);
  assert.doesNotMatch(inactive, /Серова/);
});

test("Владелец может менять роль коллеги, но не свою", () => {
  const owner = renderPage(TeamPage, { role: "owner", user: { id: 12 } });
  assert.match(owner, /Добавить участника/);
  assert.match(owner, /Роль · Ольга Серова/);
  assert.doesNotMatch(owner, /Роль · Анна Иванова/);
  assert.equal(owner.match(/Исключить/g)?.length, 1);
  const viewer = renderPage(TeamPage, { role: "viewer", user: { id: 51 } });
  assert.match(viewer, /Ольга Серова \(вы\)/);
  assert.doesNotMatch(viewer, /Добавить участника|Исключить|Роль ·/);
});

test("Загрузка доступна аналитику и владельцу, архив только владельцу", () => {
  const owner = renderPage(DatasetPage, { role: "owner" });
  assert.match(owner, /Загрузка CSV и XML/);
  assert.match(owner, /Открыть архив/);
  const analyst = renderPage(DatasetPage, { role: "analyst" });
  assert.match(analyst, /Загрузка CSV и XML/);
  assert.doesNotMatch(analyst, /Открыть архив/);
  const viewer = renderPage(DatasetPage, { role: "viewer" });
  assert.match(viewer, /Загружать файлы могут владелец и аналитики/);
  assert.doesNotMatch(viewer, /type="file"|Открыть архив/);
});

test("Наблюдателю вместо выгрузки доступна ссылка на аналитику", () => {
  const viewer = renderPage(ReportsPage, { role: "viewer" });
  assert.match(viewer, /Доступен только просмотр/);
  assert.match(viewer, /href="\/analytics"/);
  assert.doesNotMatch(viewer, /Скачать CSV/);
  const pending = renderPage(ReportsPage, { membersLoading: true });
  assert.match(pending, /role="status"/);
  assert.doesNotMatch(pending, /Скачать CSV|Доступен только просмотр/);
});
