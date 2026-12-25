import numpy as np


class L2Regularization:
    def __init__(self, strength=0.01):
        self.strength = strength

    def forward(self, weights):
        return self.strength * np.sum(weights ** 2) / 2

    def gradient(self, weights):
        return self.strength * weights
