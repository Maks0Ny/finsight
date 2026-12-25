import numpy as np


def mse(y_true, y_pred) -> float:
    return float(np.mean((y_true - y_pred) ** 2))
