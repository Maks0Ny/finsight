from math import sqrt

from .MSE import mse


def rmse(y_true, y_pred) -> float:
    return sqrt(mse(y_true, y_pred))
