import numpy as np


class DecisionTreeClassifier:
    """Бинарное дерево. В листе хранится доля класса 1 среди обучающих строк."""

    def __init__(self, max_depth=5, min_samples_split=4, min_samples_leaf=2):
        if max_depth < 1 or min_samples_split < 2 or min_samples_leaf < 1:
            raise ValueError("Проверьте ограничения глубины и размера узлов")
        self.max_depth = max_depth
        self.min_samples_split = min_samples_split
        self.min_samples_leaf = min_samples_leaf
        self.root = None

    @staticmethod
    def gini(positive_rate):
        return 2 * positive_rate * (1 - positive_rate)

    def best_split(self, X, y):
        # После сортировки достаточно одной накопленной суммы на столбец.
        # Одинаковые значения признака нельзя распределить по разным ветвям.
        best_score = self.gini(y.mean())
        best = None
        for column in range(X.shape[1]):
            order = np.argsort(X[:, column], kind="stable")
            values = X[order, column]
            sizes = np.flatnonzero(values[1:] > values[:-1]) + 1
            sizes = sizes[(sizes >= self.min_samples_leaf) & (len(y) - sizes >= self.min_samples_leaf)]
            if not len(sizes):
                continue
            positives = np.cumsum(y[order])
            left = positives[sizes - 1] / sizes
            right = (positives[-1] - positives[sizes - 1]) / (len(y) - sizes)
            scores = (sizes * self.gini(left) + (len(y) - sizes) * self.gini(right)) / len(y)
            index = scores.argmin()
            if scores[index] < best_score:
                best_score = scores[index]
                pos = sizes[index]
                threshold = (float(values[pos - 1]) + float(values[pos])) / 2
                if threshold >= values[pos]:
                    threshold = float(values[pos - 1])
                best = (column, threshold)
        return best

    def build(self, X, y, depth):
        node = {"probability": float(y.mean()), "count": len(y)}
        if depth >= self.max_depth or len(y) < self.min_samples_split or y.min() == y.max():
            return node
        split = self.best_split(X, y)
        if split is None:
            return node
        column, threshold = split
        left = X[:, column] <= threshold
        node["column"] = column
        node["threshold"] = threshold
        node["left"] = self.build(X[left], y[left], depth + 1)
        node["right"] = self.build(X[~left], y[~left], depth + 1)
        return node

    def fit(self, X: np.ndarray, y: np.ndarray):
        if X.ndim != 2 or y.shape != (len(X),) or not len(X):
            raise ValueError("Неверные размеры матрицы признаков и меток")
        if not np.isfinite(X).all() or not np.isin(y, [0, 1]).all():
            raise ValueError("Нужны конечные признаки и бинарные метки")
        self.root = self.build(X, y, depth=0)
        return self

    def walk(self, row, path=None):
        if self.root is None:
            raise ValueError("Сначала обучите дерево")
        node = self.root
        while "column" in node:
            column = node["column"]
            left = row[column] <= node["threshold"]
            if path is not None:
                path.append({
                    "column": column,
                    "value": float(row[column]),
                    "operator": "≤" if left else ">",
                    "threshold": node["threshold"],
                })
            node = node["left"] if left else node["right"]
        return node["probability"]

    def predict_proba(self, X: np.ndarray) -> np.ndarray:
        return np.array([self.walk(row) for row in X])

    def predict(self, X: np.ndarray, threshold=0.5) -> np.ndarray:
        return (self.predict_proba(X) >= threshold).astype(int)

    def decision_path(self, row: np.ndarray) -> list:
        path = []
        self.walk(row, path)
        return path
