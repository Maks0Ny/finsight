import { type ChangeEvent, type DragEvent, type FormEvent, useState } from "react";
import { Link } from "react-router";
import { formatFileSize } from "../../../entities/dataset/dataset.format";
import { useWorkerStatus } from "../../../shared/api/worker";
import { FormError } from "../../../shared/ui/FormError/FormError";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { useUploadDataset } from "./useUploadDataset";
import { DEFAULT_MAX_CSV_MB, validateDatasetFile, validateUploadDataset } from "./uploadDataset.validation";
import type { UploadDatasetProps } from "./uploadDataset.types";
import styles from "./UploadDataset.module.css";

export function UploadDataset({ organizationId, onUploaded }: UploadDatasetProps) {
  const { upload, isLoading, error, uploadedDataset, resetUpload } = useUploadDataset();
  const worker = useWorkerStatus();
  const maxMB = worker?.max_csv_mb ?? DEFAULT_MAX_CSV_MB;
  const [name, setName] = useState("");
  const [selectedFile, setSelectedFile] = useState<File | null>(null);
  const [validationError, setValidationError] = useState("");
  const [dragging, setDragging] = useState(false);

  function selectFile(file: File | null) {
    if (isLoading) return;
    if (!name.trim() || name === selectedFile?.name.replace(/\.(csv|xml)$/i, "").slice(0, 200)) {
      setName(file?.name.replace(/\.(csv|xml)$/i, "").slice(0, 200) ?? "");
    }
    setSelectedFile(file);
    setValidationError(file ? validateDatasetFile(file, maxMB) : "");
    resetUpload();
  }

  function handleFileChange(event: ChangeEvent<HTMLInputElement>) {
    const file = event.currentTarget.files?.[0];
    if (file) selectFile(file);
    // Позволяем выбрать тот же файл повторно после удаления из формы.
    event.currentTarget.value = "";
  }

  function handleDrop(event: DragEvent<HTMLLabelElement>) {
    event.preventDefault();
    setDragging(false);
    if (isLoading) return;
    if (event.dataTransfer.files.length !== 1) {
      selectFile(null);
      setValidationError("Перетащите один файл CSV или XML");
      return;
    }
    selectFile(event.dataTransfer.files[0]);
  }

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const validation = validateUploadDataset({ name, file: selectedFile }, maxMB);
    setValidationError(validation);
    if (isLoading || validation || !selectedFile) return;

    const dataset = await upload({ organizationId, name: name.trim(), file: selectedFile });
    if (dataset) {
      setName("");
      setSelectedFile(null);
      onUploaded?.(dataset);
    }
  }

  const ready = uploadedDataset?.status === "ready";
  return (
    <section className="panel padded" id="upload">
      <header className="panel-heading">
        <h2>Загрузка CSV и XML</h2>
        <div className="actions">
          <a href="/finsight-example.csv" download className={styles.sample}>
            <Icon name="download" size={17} /> Пример CSV
          </a>
          <a href="/finsight-example.xml" download className={styles.sample}>
            <Icon name="download" size={17} /> Пример XML
          </a>
        </div>
      </header>
      {worker?.enabled && !worker.worker && (
        <p className="notice" role="status">{worker.redis
          ? "Воркер пока не отвечает. Обработка начнётся после его запуска."
          : "Redis недоступен. Воркер сможет получить задания из базы данных."}</p>
      )}
      <form className={styles.form} onSubmit={handleSubmit}>
        <label className={`${styles.dropzone} ${dragging ? styles.dragging : ""}`}
          onDragOver={event => { event.preventDefault(); if (!isLoading) setDragging(true); }}
          onDragLeave={() => setDragging(false)}
          onDrop={handleDrop}>
          <input type="file" id="dataset_file" name="file" accept=".csv,.xml,text/csv,application/xml,text/xml" className={styles.fileInput}
            aria-label="Выбрать файл CSV или XML" onChange={handleFileChange} disabled={isLoading} />
          <Icon name={selectedFile ? "file" : "upload"} size={27} />
          {selectedFile ? (
            <>
              <strong>{selectedFile.name}</strong>
              <span>{formatFileSize(selectedFile.size)} · Заменить файл</span>
            </>
          ) : (
            <>
              <strong>Выберите файл <span>или перетащите сюда</span></strong>
              <span>CSV или XML в кодировке UTF-8 · до {maxMB} МБ</span>
            </>
          )}
        </label>
        <div className={styles.controls}>
          <label className="field" htmlFor="dataset_name">
            Название датасета
            <input id="dataset_name" name="dataset_name" type="text" value={name}
              placeholder="Например, продажи за ноябрь" maxLength={200} disabled={isLoading}
              onChange={event => { setName(event.target.value); setValidationError(selectedFile ? validateDatasetFile(selectedFile, maxMB) : ""); resetUpload(); }} />
          </label>
          <div className="actions">
            <button type="submit" className="primary" disabled={isLoading || !!validateDatasetFile(selectedFile, maxMB)}>
              {isLoading ? "Загрузка…" : "Загрузить датасет"}
            </button>
            {selectedFile && (
              <button type="button" className="text-button" onClick={() => selectFile(null)} disabled={isLoading}>
                Убрать файл
              </button>
            )}
          </div>
        </div>
        <FormError message={validationError || error} />
        {uploadedDataset && (
          <p className={ready ? "success-message" : "notice"} role="status">
            {ready
              ? `Импортировано операций: ${uploadedDataset.imported_rows.toLocaleString("ru-RU")}. Пропущено: ${uploadedDataset.invalid_rows.toLocaleString("ru-RU")}. `
              : uploadedDataset.error_message || "Файл принят. Статус импорта обновляется в списке ниже. "}
            {" "}<Link to={`/datasets/${uploadedDataset.id}`}>Открыть датасет</Link>
          </p>
        )}
      </form>
      <details className={styles.instructions}>
        <summary>Как подготовить CSV или XML</summary>
        <p><strong>CSV.</strong> Укажите сумму в столбце <code>amount</code>, <code>amt</code> или «Сумма». Поступления записывайте со знаком плюс или без знака, расходы — со знаком минус.</p>
        <p>Можно добавить дату, описание, категорию, код валюты и исходную метку 0 или 1. Разделитель — запятая, точка с запятой или табуляция.</p>
        <p><strong>XML.</strong> Внутри <code>&lt;transactions&gt;</code> каждая операция — отдельный
          {" "}<code>&lt;transaction&gt;</code> с полями в тегах. Обязательно поле <code>&lt;amount&gt;</code>.
          {" "}Без атрибутов и DOCTYPE. В обоих примерах сверху одни и те же 53 операции.</p>
        <p><a download href="/finsight-check.xml">Скачать XML с двумя ошибками</a> для проверки импорта.
          {" "}Откройте карточку файла, чтобы увидеть причину пропуска каждой операции.</p>
        <p><a download href="/finsight-currency.csv">Скачать пример с разными валютами</a> для проверки пересчёта по курсу ЦБ.</p>
        <p>Для ML загрузите два учебных файла — <a download href="/finsight-ml-train.csv">480 строк для обучения</a>
          {" "}и <a download href="/finsight-ml-test.csv">240 для проверки</a>. Обучите модель на первом и примените её ко второму.</p>
      </details>
    </section>
  );
}
