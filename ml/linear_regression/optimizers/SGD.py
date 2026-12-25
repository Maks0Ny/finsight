from .gradient_descent import GradientDescent


class SGD(GradientDescent):
    # Обновляем параметры после каждой строки.
    batch_size = 1
