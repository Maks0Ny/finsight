import test from "node:test";
import assert from "node:assert/strict";
import { validateLoginForm } from "../../src/features/auth/login/login.validation.ts";
import { validateRegisterForm } from "../../src/features/auth/register/register.validation.ts";
import { validateCreateOrganization } from "../../src/features/organization/create/createOrganization.validation.ts";
import { validateUploadDataset, validateDatasetFile } from "../../src/features/dataset/upload/uploadDataset.validation.ts";
import { formatFileSize, formatDate, importing } from "../../src/entities/dataset/dataset.format.ts";
import { formatMoney, currencyLabel, formatDay } from "../../src/entities/transaction/transaction.format.ts";

test("Вход требует почту и пароль", () => {
  const values = { email: "student@example.org", password: "example1", remember: false };
  assert.equal(validateLoginForm(values), null);
  assert.ok(validateLoginForm({ ...values, email: "   " }));
  assert.ok(validateLoginForm({ ...values, password: "" }));
});

test("Отчество необязательно, подтверждение пароля должно совпадать", () => {
  const values = {
    name: "Ольга", secondName: "Смирнова", middleName: "", email: "student@example.org",
    password: "example1", confirmPassword: "example1",
  };
  assert.equal(validateRegisterForm(values), null);
  for (const field of ["name", "secondName", "email", "password", "confirmPassword"]) {
    assert.ok(validateRegisterForm({ ...values, [field]: " " }), field);
  }
  assert.ok(validateRegisterForm({ ...values, password: "1234567", confirmPassword: "1234567" }));
});

test("Ограничения названия и короткого адреса совпадают со схемой организации", () => {
  const valid = { name: "Компания", slug: "my-team-2026" };
  assert.equal(validateCreateOrganization(valid), "");
  assert.equal(validateCreateOrganization({ name: "Я".repeat(200), slug: "a".repeat(100) }), "");
  for (const slug of ["", "ab", "Большой", "Abc", "a--b", "abc-", "-abc", "ab c", "a".repeat(101)]) {
    assert.ok(validateCreateOrganization({ ...valid, slug }), slug);
  }
  assert.ok(validateCreateOrganization({ ...valid, name: " " }));
  assert.ok(validateCreateOrganization({ ...valid, name: "А".repeat(201) }));
});

test("Проверка расширения, названия и лимита размера CSV", () => {
  const file = { name: "операции.CSV", size: 400 * 1024 * 1024 };
  assert.equal(validateUploadDataset({ name: "Май", file }), "");
  assert.ok(validateUploadDataset({ name: "  ", file }));
  assert.ok(validateUploadDataset({ name: "n".repeat(201), file }));
  assert.ok(validateDatasetFile(null));
  assert.ok(validateDatasetFile({ ...file, size: 0 }));
  assert.ok(validateDatasetFile({ ...file, size: file.size + 1 }));
  assert.match(validateUploadDataset({ name: "Май", file }, 10), /10 МБ/);
  assert.equal(validateDatasetFile({ ...file, size: 10 * 1024 * 1024 }, 10), "");
  assert.ok(validateDatasetFile({ ...file, name: "data.csv.xls" }));
  assert.ok(validateDatasetFile({ ...file, name: "x".repeat(252) + ".csv" }));
});

test("XML проходит ту же проверку названия и размера, что и CSV", () => {
  const file = { name: "выписка.Xml", size: 1024 };
  assert.equal(validateUploadDataset({ name: "Декабрь", file }), "");
  assert.ok(validateDatasetFile({ ...file, name: "xml" }));
  assert.ok(validateDatasetFile({ ...file, name: "выписка.xml.exe" }));
  assert.ok(validateDatasetFile({ ...file, size: 0 }));
  assert.ok(validateDatasetFile({ ...file, size: 1024 * 1024 + 1 }, 1));
});

test("Форматирование сумм не добавляет валюту к строкам, где её нет", () => {
  assert.equal(formatMoney(null, "RUB"), "—");
  assert.equal(formatMoney("12.34", null), "12,34");
  assert.match(formatMoney("-14.50", "RUB"), /-14,5.*₽/);
  assert.equal(formatFileSize(0), "0 Б");
  assert.equal(formatFileSize(1024 * 1024), "1 МБ");
});

test("Денежные итоги сохраняют четыре знака и точность NUMERIC(20, 4)", () => {
  assert.equal(formatMoney("0.0001", null), "0,0001");
  assert.equal(formatMoney("9999999999999999.1234", null).replace(/\s/g, ""), "9999999999999999,1234");
});

test("Даты соответствуют часовому поясу организации", () => {
  const instant = "2026-02-01T22:30:00Z";
  assert.match(formatDate(instant, "Europe/Moscow"), /02\.02\.2026.*01:30/);
  assert.equal(formatDate(instant, "unknown"), formatDate(instant, "UTC"));
  assert.equal(formatDate(null), "—");
});

test("Размер файла переключается на КБ и МБ на границах единиц", () => {
  assert.equal(formatFileSize(1023), "1023 Б");
  assert.equal(formatFileSize(1024), "1 КБ");
  assert.equal(formatFileSize(1536), "1,5 КБ");
  assert.equal(formatFileSize(1048576 + 10240), "1,01 МБ");
});

test("Опрос датасета заканчивается при успехе и при ошибке", () => {
  for (const status of ["uploaded", "validating", "importing"]) assert.ok(importing(status), status);
  for (const status of ["ready", "failed", "invalid"]) assert.equal(importing(status), false, status);
});

test("На графике подпись даты зависит от интервала, отсутствующая валюта отмечена явно", () => {
  assert.equal(currencyLabel(null), "Без валюты");
  assert.equal(currencyLabel("EUR"), "EUR");
  assert.equal(formatDay("2025-01-02", "year"), "2025");
  assert.match(formatDay("2025-01-02", "month"), /янв.*25/);
  assert.match(formatDay("2025-01-02", "day"), /^2.*янв/);
});
