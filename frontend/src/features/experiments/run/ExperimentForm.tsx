import { useState, type FormEvent } from "react";
import { currencyLabel } from "../../../entities/transaction/transaction.format";
import { modelNames, type ExperimentRequest, type ModelType } from "../../../entities/experiment/experiment.types";
import type { CurrencySample } from "../../../entities/dataset/dataset.types";
import { Icon } from "../../../shared/ui/Icon/Icon";
import { FormError } from "../../../shared/ui/FormError/FormError";
import styles from "./ExperimentForm.module.css";

type ExperimentFormProps = {
  profiles: CurrencySample[];
  isRunning: boolean;
  error: string;
  onRun: (data: ExperimentRequest) => void;
};

export const featureNames = {
  both: "Время и категория",
  calendar: "Время операции",
  category: "Категория",
};

export function ExperimentForm({ profiles, isRunning, error, onRun }: ExperimentFormProps) {
  const [model, setModel] = useState<ModelType>("linear_regression");
  const [index, setIndex] = useState(0);
  const [automatic, setAutomatic] = useState(true);
  const [regularization, setRegularization] = useState("none");
  const profile = profiles[index];
  const linear = model === "linear_regression";
  const tree = model === "decision_tree";
  const enough = linear ? profile.rows >= 10 :
    profile.labeled >= 10 && profile.positives >= 2 && profile.labeled - profile.positives >= 2;

  function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!enough || isRunning) return;
    const data = new FormData(event.currentTarget);
    const values: ExperimentRequest = { model_type: model, currency: profile.currency };
    data.forEach((value, name) => {
      if (name === "balance_classes") return;
      const text = ["features", "regularization", "loss"].includes(name);
      Object.assign(values, { [name]: text ? value : Number(value) });
    });
    if (model === "logistic_regression") {
      values.balance_classes = data.has("balance_classes");
      values.auto_threshold = automatic;
    }
    onRun(values);
  }

  return (
    <form className="panel padded" onSubmit={handleSubmit}>
      <div className="panel-heading">
        <div>
          <h2>Новый эксперимент</h2>
          <p>{linear ? "Оцените ожидаемую сумму и найдите операции с большими отклонениями."
            : "Оцените вероятность метки 1 из файла. Модель учитывает сумму и выбранные признаки."}</p>
        </div>
      </div>
      <fieldset disabled={isRunning} className={styles.controls}>
        <div className={styles.fields}>
          <label className="field">Модель
            <select aria-label="Модель" value={model} onChange={event => setModel(event.target.value as ModelType)}>
              {Object.entries(modelNames).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
            </select>
          </label>
          <label className="field">Признаки
            <select name="features">
              {Object.entries(featureNames).map(([key, name]) => <option key={key} value={key}>{name}</option>)}
            </select>
          </label>
          <label className="field">Валюта
            <select value={index} onChange={event => setIndex(Number(event.target.value))}>
              {profiles.map(({ currency }, i) => <option key={i} value={i}>{currencyLabel(currency)}</option>)}
            </select>
          </label>
          {model === "logistic_regression" && <label className="field">Подбор порога
            <select value={automatic ? "auto" : "manual"} onChange={event => setAutomatic(event.target.value === "auto")}>
              <option value="auto">По F1 на обучении</option><option value="manual">Вручную</option>
            </select>
          </label>}
          {(tree || (!linear && !automatic)) && <label className="field">Порог класса 1
            <input type="number" defaultValue="0.5" name="threshold" min="0.01" max="0.99" step="0.01" required />
          </label>}
        </div>
        <details className={styles.more}>
          <summary>Параметры обучения</summary>
          <div className={styles.fields} key={model}>
            <label className="field">Доля проверки
              <select name="test_fraction" defaultValue="0.2">
                {[10, 20, 25, 30, 40].map(n => <option key={n} value={n / 100}>{n}%</option>)}
              </select>
            </label>
            {!linear && <label className="field">Seed выборки
              <input type="number" defaultValue="42" name="seed" min="0" max="2147483647" required />
            </label>}
            {tree ? <>
              <label className="field">Глубина
                <input type="number" name="max_depth" min="1" max="8" defaultValue="5" required />
              </label>
              <label className="field">Минимум для деления
                <input type="number" name="min_samples_split" min="2" max="200" defaultValue="4" required />
              </label>
              <label className="field">Минимум в листе
                <input type="number" name="min_samples_leaf" min="1" max="100" defaultValue="2" required />
              </label>
            </> : <>
              <label className="field">Эпохи
                <input type="number" defaultValue="100" name="epochs" min="10" max="300" required />
              </label>
              <label className="field">Шаг обучения
                <input type="number" defaultValue="0.05" step="0.001" min="0.001" max="0.1" name="learning_rate" required />
              </label>
              {linear && <label className="field">Функция потерь
                <select name="loss">
                  <option value="mse">MSE</option><option value="mae">MAE</option><option value="huber">Хьюбера</option>
                </select>
              </label>}
              <label className="field">Регуляризация
                <select name="regularization" value={regularization} onChange={event => setRegularization(event.target.value)}>
                  <option value="none">Без штрафа</option><option value="l1">L1</option><option value="l2">L2</option>
                </select>
              </label>
              {regularization !== "none" && <label className="field">Сила штрафа
                <input type="number" name="strength" defaultValue="0.01" step="0.001" min="0" max="1" required />
              </label>}
            </>}
          </div>
          {model === "logistic_regression" && <label className={styles.check}>
            <input type="checkbox" name="balance_classes" defaultChecked /> Увеличить вес редкого класса
          </label>}
        </details>
        <div className={styles.bottom}>
          <p className="muted">
            {linear ? "До 10 000 строк по порядку в файле. Последняя часть отводится на проверку."
              : `Размечено ${profile.labeled.toLocaleString("ru-RU")}, с меткой 1 — ${profile.positives.toLocaleString("ru-RU")}. До 10 000 строк с сохранением долей классов.`}
            {" "}Прогнозы сохраняются для всех операций выбранной валюты.
          </p>
          <button type="submit" className="primary" disabled={!enough}>
            <Icon name="experiments" size={18} />{isRunning ? "Отправляем…" : "Запустить"}
          </button>
        </div>
      </fieldset>
      {!enough && <p className="notice">{linear ? "Требуется не менее 10 операций одной валюты."
        : "Нужно не менее 10 размеченных операций одной валюты, включая хотя бы две каждого класса."}</p>}
      <FormError message={error} />
    </form>
  );
}
