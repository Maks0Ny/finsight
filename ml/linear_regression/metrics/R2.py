import numpy as np


def r2(y_true, y_pred) -> float | None:
    total = np.sum((y_true - y_true.mean()) ** 2)
    if total == 0:
        return None
    return float(1 - np.sum((y_true - y_pred) ** 2) / total)
