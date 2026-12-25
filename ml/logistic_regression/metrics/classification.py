import numpy as np


def roc_auc(labels, probabilities):
    """Доля правильно упорядоченных пар классов. За равенство даём половину."""
    positives = int(labels.sum())
    negatives = len(labels) - positives
    if not positives or not negatives:
        return None
    _, groups = np.unique(probabilities, return_inverse=True)
    pos = np.bincount(groups, weights=labels)
    neg = np.bincount(groups, weights=1 - labels)
    wins = np.sum(pos * (np.cumsum(neg) - 0.5 * neg))
    return float(wins / (positives * negatives))


def classification_metrics(labels: np.ndarray, probabilities: np.ndarray, threshold: float) -> dict:
    predicted = probabilities >= threshold
    positive = labels == 1
    tp = int(np.sum(predicted & positive))
    tn = int(np.sum(~predicted & ~positive))
    fp = int(np.sum(predicted & ~positive))
    fn = int(np.sum(~predicted & positive))
    return metrics_from_counts(tp, tn, fp, fn, roc_auc(labels, probabilities))


def metrics_from_counts(tp, tn, fp, fn, auc):
    total = tp + tn + fp + fn
    if not total:
        return {}
    return {
        "accuracy": (tp + tn) / total,
        "precision": tp / (tp + fp) if tp + fp else 0.0,
        "recall": tp / (tp + fn) if tp + fn else 0.0,
        "f1": 2 * tp / (2 * tp + fp + fn) if 2 * tp + fp + fn else 0.0,
        "roc_auc": auc,
        "positive_rate": (tp + fn) / total,
        "tp": tp, "tn": tn, "fp": fp, "fn": fn,
    }


def select_threshold(labels: np.ndarray, probabilities: np.ndarray) -> float:
    """Выбираем порог по F1 на train. Проверочные метки сюда не передаются."""
    positives = int(labels.sum())
    best_score, threshold = -1.0, 0.5
    for step in range(1, 100):
        candidate = step / 100
        predicted = probabilities >= candidate
        true_positives = int(labels[predicted].sum())
        score = 2 * true_positives / max(1, positives + int(predicted.sum()))
        # При равенстве результатов предпочитаем порог ближе к обычным 0.5.
        if score > best_score or (score == best_score and abs(candidate - 0.5) < abs(threshold - 0.5)):
            best_score, threshold = score, candidate
    return threshold
