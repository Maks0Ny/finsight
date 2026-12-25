import numpy as np

from ml.linear_regression.models.linear_regression import LinearRegression


def sigmoid(scores: np.ndarray) -> np.ndarray:
    # logaddexp позволяет считать сигмоиду даже для больших по модулю значений.
    return np.exp(-np.logaddexp(0.0, -scores))


class LogisticRegression(LinearRegression):
    # forward возвращает X @ weights + bias. Функция потерь работает с этими
    # значениями напрямую, а вероятность нужна при оценке и прогнозировании.
    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return sigmoid(super().predict(X))

    def predict(self, X: np.ndarray, threshold=0.5) -> np.ndarray:
        return (self.predict_proba(X) >= threshold).astype(int)
