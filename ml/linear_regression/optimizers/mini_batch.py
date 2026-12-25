from ..configs import BATCH_SIZE, LEARNING_RATE
from .gradient_descent import GradientDescent


class MiniBatch(GradientDescent):
    def __init__(self, learning_rate=LEARNING_RATE, batch_size=BATCH_SIZE):
        super().__init__(learning_rate)
        if batch_size < 1:
            raise ValueError("Размер пакета должен быть положительным")
        self.batch_size = batch_size
