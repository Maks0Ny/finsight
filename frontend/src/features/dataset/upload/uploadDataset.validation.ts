import type {
  UploadDatasetFormValues,
} from "./uploadDataset.types";

const MAX_DATASET_NAME_LENGTH = 200;

export const DEFAULT_MAX_CSV_MB = 400;

export function validateUploadDataset(
  values: UploadDatasetFormValues,
  maxMB = DEFAULT_MAX_CSV_MB,
): string {
  const name = values.name.trim();

  if (!name) {
    return "Введите название датасета";
  }

  if (name.length > MAX_DATASET_NAME_LENGTH) {
    return "Название не должно превышать 200 символов";
  }

  return validateDatasetFile(values.file, maxMB);
}

export function validateDatasetFile(file: File | null, maxMB = DEFAULT_MAX_CSV_MB): string {
  if (!file) {
    return "Выберите файл CSV или XML";
  }

  if (!/\.(csv|xml)$/i.test(file.name)) {
    return "Выберите файл с расширением .csv или .xml";
  }

  if (file.name.length > 255) {
    return "Имя файла не должно превышать 255 символов";
  }

  if (file.size === 0) {
    return "Выбранный файл пуст";
  }

  if (file.size > maxMB * 1024 * 1024) {
    return `Размер файла не должен превышать ${maxMB} МБ`;
  }

  return "";
}
