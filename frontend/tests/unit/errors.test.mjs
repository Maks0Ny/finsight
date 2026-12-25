import test from "node:test";
import assert from "node:assert/strict";
import { vite } from "./vite.mjs";

const { ApiError } = await vite.ssrLoadModule("/src/shared/api/ApiError.ts");
const { getRequestError } = await vite.ssrLoadModule("/src/shared/api/useRequest.ts");
const { getMembersError } = await vite.ssrLoadModule("/src/features/organization/members/members.errors.ts");
const { getDatasetListError, DATASET_LIST_ERRORS } = await vite.ssrLoadModule("/src/features/dataset/list/datasetList.errors.ts");
const { getUploadDatasetError, UPLOAD_DATASET_ERRORS } = await vite.ssrLoadModule("/src/features/dataset/upload/uploadDataset.errors.ts");
const { getOrganizationListError, ORGANIZATION_LIST_ERRORS } = await vite.ssrLoadModule("/src/features/organization/list/organization.errors.ts");
const { getOrganizationCreateError, ORGANIZATION_CREATE_ERRORS } = await vite.ssrLoadModule("/src/features/organization/create/createOrganization.errors.ts");

for (const [name, describe, messages] of [
  ["Список организаций", getOrganizationListError, ORGANIZATION_LIST_ERRORS],
  ["Создание организации", getOrganizationCreateError, ORGANIZATION_CREATE_ERRORS],
  ["Список датасетов", getDatasetListError, DATASET_LIST_ERRORS],
  ["Загрузка файла", getUploadDatasetError, UPLOAD_DATASET_ERRORS],
]) {
  test(name + " различает ошибки доступа, сервера, сети и неизвестные ошибки", () => {
    assert.equal(describe(new ApiError("", 401)), messages.unauthorized);
    assert.equal(describe(new ApiError("", 403)), messages.forbidden);
    assert.equal(describe(new ApiError("", 500)), messages.serverUnavailable);
    assert.equal(describe(new TypeError("offline")), messages.serverUnavailable);
    assert.equal(describe(new ApiError("", 400)), messages.unknown);
    assert.equal(describe(new Error()), messages.unknown);
  });
}

test("Для файла различаются превышение лимита, ошибка содержимого и отсутствие организации", () => {
  assert.equal(getDatasetListError(new ApiError("", 404)), DATASET_LIST_ERRORS.organizationNotFound);
  assert.equal(getUploadDatasetError(new ApiError("", 404)), UPLOAD_DATASET_ERRORS.organizationNotFound);
  assert.equal(getUploadDatasetError(new ApiError("", 413)), UPLOAD_DATASET_ERRORS.fileTooLarge);
  assert.equal(getUploadDatasetError(new ApiError("", 422)), UPLOAD_DATASET_ERRORS.invalidFile);
});

test("При создании организации занятый адрес отличается от некорректных данных", () => {
  assert.equal(getOrganizationCreateError(new ApiError("", 409)), ORGANIZATION_CREATE_ERRORS.slugExists);
  assert.equal(getOrganizationCreateError(new ApiError("", 422)), ORGANIZATION_CREATE_ERRORS.invalidData);
});

test("Подсказка об участниках учитывает действие и статус ответа", () => {
  assert.match(getMembersError(new ApiError("", 403)), /прав/);
  assert.equal(getMembersError(new ApiError("", 404)), "Организация не найдена");
  assert.match(getMembersError(new ApiError("", 404), true), /Пользователь или организация/);
  assert.match(getMembersError(new ApiError("", 409), true), /уже состоит/);
  assert.match(getMembersError(new ApiError("", 422), true), /ID и роль/);
  assert.match(getMembersError(new TypeError(), true), /добавить/);
  assert.match(getMembersError(new TypeError()), /загрузить список/);
});

test("Детали ожидаемых ошибок показываются только для текстового поля detail", () => {
  const details = { detail: "Датасет ещё обрабатывается" };
  for (const code of [409, 422, 503]) {
    assert.equal(getRequestError(new ApiError("", code, details)), details.detail);
  }
  assert.match(getRequestError(new ApiError("", 422, { detail: [{}] })), /параметры/);
  assert.match(getRequestError(new ApiError("", 403)), /прав/);
  assert.match(getRequestError(new ApiError("", 404)), /не найдены/);
  assert.equal(getRequestError(new ApiError("", 500, details)), getRequestError(new TypeError()));
});
