import { formatMoney } from "../../../entities/transaction/transaction.format";
import type { Experiment } from "../../../entities/experiment/experiment.types";
import { featureNames } from "./ExperimentForm";
import styles from "./ExperimentMetrics.module.css";

function decimal(value: number | null) {
  return value?.toLocaleString("ru-RU", { maximumFractionDigits: 4 }) ?? "—";
}

export function percent(value: number | null) {
  return value?.toLocaleString("ru-RU", { style: "percent", maximumFractionDigits: 2 }) ?? "—";
}

function LossChart({ loss }: { loss: number[] }) {
  const minimum = Math.min(...loss);
  const range = Math.max(...loss) - minimum;
  const points = loss.map((value, i) => {
    const x = i * 400 / Math.max(1, loss.length - 1);
    const y = range ? 95 - (value - minimum) * 90 / range : 50;
    return `${x},${y}`;
  });

  return (
    <figure className={styles.chart}>
      <figcaption>Потери на обучении · от {decimal(loss[0])} до {decimal(loss[loss.length - 1])}</figcaption>
      <svg viewBox="0 0 400 100" preserveAspectRatio="none" role="img" aria-label="Изменение функции потерь по эпохам">
        <polyline points={points.join(" ")} fill="none" stroke="currentColor" strokeWidth="2" vectorEffect="non-scaling-stroke" />
      </svg>
      <div><span>1-я эпоха</span><span>{loss.length}-я эпоха</span></div>
    </figure>
  );
}

export function ExperimentMetrics({ experiment }: { experiment: Experiment }) {
  const { metrics: m, hyperparameters: params, currency, model_type, train_rows, test_rows } = experiment;
  const linear = model_type === "linear_regression";
  const tree = model_type === "decision_tree";
  const fields = linear ? [
    ["Средняя ошибка (MAE)", formatMoney(m.mae, currency)],
    ["Ошибка RMSE", formatMoney(m.rmse, currency)],
    ["Коэффициент R²", decimal(m.r2)],
    ["MAE среднего значения", formatMoney(m.baseline_mae, currency)],
  ] : [
    ["Точность срабатываний", percent(m.precision)],
    ["Полнота", percent(m.recall)],
    ["F1", decimal(m.f1)],
    ["ROC AUC", decimal(m.roc_auc)],
    ["Верных ответов", percent(m.accuracy)],
    ["Доля метки 1", percent(m.positive_rate)],
  ];

  return (
    <>
      <p className="muted">
        {featureNames[params.features]}{!linear && " и сумма"}
        {" · Обучение — "}{train_rows.toLocaleString("ru-RU")} строк
        {" · Проверка — "}{test_rows.toLocaleString("ru-RU")}
        {!linear && ` · Порог — ${decimal(experiment.decision_threshold)}${params.auto_threshold ? " по F1 на обучении" : ""}`}
      </p>
      {!linear && test_rows > 0 && (m.tp ?? 0) + (m.fn ?? 0) < 10 &&
        <p className="notice">В проверке меньше 10 операций с меткой 1. Даже одна ошибка заметно меняет метрики.</p>}
      {!!test_rows ? <>
        <dl className={styles.metrics}>
          {fields.map(([name, value]) => <div key={name}><dt>{name}</dt><dd>{value}</dd></div>)}
        </dl>
        {linear ? (
          <p className="muted">
            Чем меньше MAE, тем точнее оценка. Последняя карточка показывает ошибку при прогнозе одной средней суммы для каждой операции.
          </p>
        ) : (
          <div className={styles.confusion}>
            <p><span className="positive">Верно отмечено</span><strong>{decimal(m.tp)}</strong></p>
            <p><span>Ложные срабатывания</span><strong>{decimal(m.fp)}</strong></p>
            <p><span>Пропущено</span><strong>{decimal(m.fn)}</strong></p>
            <p><span>Верно отклонено</span><strong>{decimal(m.tn)}</strong></p>
          </div>
        )}
      </> : <p className="notice">В этом файле нет исходных меток. Прогнозы доступны, оценить точность пока нельзя.</p>}
      <details className={styles.details}>
        <summary>Как получен результат</summary>
        <p>Признаки · {experiment.feature_names.join(", ") || featureNames[params.features]}</p>
        {tree ? <p>Глубина до {params.max_depth} · Минимум для деления {params.min_samples_split} · В листе от {params.min_samples_leaf} строк</p>
          : <p>{params.epochs} эпох · Шаг {decimal(params.learning_rate)}
            {linear ? ` · ${params.loss?.toUpperCase() ?? "MSE"}` : " · Бинарная кросс-энтропия"}
            {params.regularization && params.regularization !== "none" && ` · ${params.regularization.toUpperCase()} (${decimal(params.strength)})`}
          </p>}
        {!linear && <>
          <p>Seed {params.seed} · Точность показывает долю верных срабатываний. Полнота показывает, какую долю операций с меткой 1 нашла модель. F1 объединяет их в одну оценку.</p>
          {params.balance_classes && !tree && <p>Классы взвешены. Оценка модели служит для ранжирования и может отличаться от фактической частоты события.</p>}
        </>}
        {linear && m.mse != null && <p>Средний квадрат ошибки (MSE) · {decimal(m.mse)}</p>}
        {experiment.loss_history.length > 0 && <LossChart loss={experiment.loss_history} />}
      </details>
    </>
  );
}
