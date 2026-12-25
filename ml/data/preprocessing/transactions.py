from collections import Counter
from zoneinfo import ZoneInfo

import numpy as np


def split_indices(rows, classification, test_fraction, seed):
    """Для сумм сохраняем порядок CSV, для меток делим каждый класс отдельно."""
    indices = np.arange(len(rows))
    if not classification:
        split = int(len(rows) * (1 - test_fraction))
        return indices[:split], indices[split:]

    rng = np.random.default_rng(seed)
    train, test = [], []
    labels = np.array([row.source_label for row in rows])
    for label in (0, 1):
        group = rng.permutation(indices[labels == label])
        if len(group) < 2:
            raise ValueError("Для классификации нужны хотя бы две операции каждого класса 0 и 1.")
        size = max(1, round(len(group) * test_fraction))
        train.extend(group[size:])
        test.extend(group[:size])
    return np.sort(train), np.sort(test)


def feature_matrix(rows, config):
    """Используем тот же порядок признаков при обучении и при прогнозе."""
    columns = []
    names = []
    if config["classification"]:
        amounts = np.array([float(row.amount) for row in rows])
        # Избегаем огромного шага градиента на крупных суммах.
        scaled = (np.sign(amounts) * np.log1p(np.abs(amounts)) - config["amount_mean"]) / config["amount_scale"]
        columns.append(np.clip(scaled, -5, 5))
        names.append("Сумма (логарифм, стандартная шкала)")
    if config["calendar"]:
        zone = ZoneInfo(config["timezone"])
        dates = [row.transaction_time.astimezone(zone) if row.transaction_time else None for row in rows]
        columns.extend([
            [date.hour / 23 if date else 0 for date in dates],
            [int(date.weekday() >= 5) if date else 0 for date in dates],
            [int(date is not None) for date in dates],
            [int(date.hour >= 22 or date.hour < 6) if date else 0 for date in dates],
        ])
        names.extend(["Час / 23", "Выходной", "Есть дата", "Ночь (22–06)"])
    for category in config["categories"]:
        columns.append([int(row.category == category) for row in rows])
        names.append("Категория «" + category + "»")
    if not columns:
        raise ValueError("Нет данных для выбранных признаков.")
    return np.array(columns, dtype=float).T, names


def fit_preprocessor(training, features, classification, zone):
    # Статистики и словарь категорий вычисляются исключительно на train.
    categories = Counter(row.category for row in training if row.category)
    config = {
        "classification": classification,
        "timezone": zone.key,
        "calendar": features in {"calendar", "both"},
        "categories": [c for c, _ in categories.most_common(16)] if features in {"category", "both"} else [],
    }
    if classification:
        amounts = np.array([float(row.amount) for row in training])
        values = np.sign(amounts) * np.log1p(np.abs(amounts))
        config["amount_mean"] = float(values.mean())
        config["amount_scale"] = float(values.std()) or 1.0

    X, names = feature_matrix(training, config)
    config["columns"] = np.flatnonzero(np.ptp(X, axis=0) > 0).tolist()
    if not config["columns"]:
        raise ValueError("Выбранные признаки не различаются в обучающей части. Выберите другие признаки.")
    return config, [names[i] for i in config["columns"]]


def transform(rows, config):
    matrix, _ = feature_matrix(rows, config)
    return matrix[:, config["columns"]]
