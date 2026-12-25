import numpy as np

from ..configs import EPOCHS


class Trainer:
    def __init__(self, model, loss, optimizer, epochs=EPOCHS, regularization=None, seed=42):
        self.model = model
        self.loss = loss
        self.optimizer = optimizer
        self.epochs = epochs
        self.regularization = regularization
        self.seed = seed
        self.loss_history = []

    def fit(self, X: np.ndarray, y: np.ndarray) -> list:
        if X.ndim != 2 or y.shape != (len(X),) or not len(X):
            raise ValueError("Для каждой строки X требуется одно значение y")

        self.model.initialize_weights(X.shape[1])
        self.loss_history.clear()
        rng = np.random.default_rng(self.seed)
        batch_size = self.optimizer.batch_size or len(X)

        for _ in range(self.epochs):
            # Для обычного градиентного спуска используем всю матрицу сразу.
            order = rng.permutation(len(X)) if batch_size < len(X) else None
            for start in range(0, len(X), batch_size):
                indices = order[start:start + batch_size] if order is not None else slice(None)
                batch = X[indices]
                y_pred = self.model.forward(batch)
                grad_output = self.loss.gradient(y[indices], y_pred)
                dw, db = self.model.backward(batch, grad_output)

                # Штраф применяется только к весам, смещение оставляем свободным.
                if self.regularization:
                    dw += self.regularization.gradient(self.model.weights)
                self.model.weights, self.model.bias = self.optimizer.step(
                    self.model.weights, self.model.bias, dw, db
                )

            loss_value = self.loss.forward(y, self.model.forward(X))
            if self.regularization:
                loss_value += self.regularization.forward(self.model.weights)
            if not np.isfinite(loss_value):
                raise ValueError("Обучение расходится. Уменьшите шаг обучения.")
            self.loss_history.append(float(loss_value))

        self.model.is_fitted = True
        return self.loss_history
