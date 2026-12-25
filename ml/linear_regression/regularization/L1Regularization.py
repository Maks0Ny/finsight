import numpy as np


class L1Regularization:
    def __init__(self, strength=0.01):
        self.strength = strength

    def forward(self, weights):
        return self.strength * np.abs(weights).sum()

    def gradient(self, weights):
        return self.strength * np.sign(weights)
