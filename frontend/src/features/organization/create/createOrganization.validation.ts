import type { CreateOrganizationFormValues } from "./createOrganization.types";

export function validateCreateOrganization(
  values: CreateOrganizationFormValues,
): string {
  const name = values.name.trim();
  const slug = values.slug.trim();

  if (!name) return "Введите название организации";
  if (name.length > 200) return "Название не должно превышать 200 символов";
  if (slug.length < 3 || slug.length > 100) {
    return "Короткий адрес должен содержать от 3 до 100 символов";
  }
  if (!/^[a-z0-9]+(?:-[a-z0-9]+)*$/.test(slug)) {
    return "Используйте строчные латинские буквы и цифры, разделяя слова одним дефисом";
  }
  return "";
}
