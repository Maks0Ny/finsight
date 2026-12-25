import numpy as np

from ..models.logistic_regression import sigmoid


class BinaryCrossEntropy:
    def __init__(self, weights=(1.0, 1.0)):
        self.weights = weights

    def sample_weights(self, y_true):
        return np.where(y_true == 1, self.weights[1], self.weights[0])

    def forward(self, y_true: np.ndarray, scores: np.ndarray) -> float:
        # log(1 + exp(score)) - y * score без переполнения экспоненты.
        losses = np.logaddexp(0.0, scores) - y_true * scores
        return float(np.mean(losses * self.sample_weights(y_true)))

    def gradient(self, y_true: np.ndarray, scores: np.ndarray) -> np.ndarray:
        return (sigmoid(scores) - y_true) * self.sample_weights(y_true) / len(y_true)
