import numpy as np
import pytest

from ml.decision_tree.models.decision_tree import DecisionTreeClassifier
from ml.linear_regression.losses.MSE import MSELoss
from ml.linear_regression.metrics.MAE import mae
from ml.linear_regression.metrics.MSE import mse
from ml.linear_regression.metrics.R2 import r2
from ml.linear_regression.metrics.RMSE import rmse
from ml.linear_regression.models.linear_regression import LinearRegression
from ml.linear_regression.optimizers.gradient_descent import GradientDescent
from ml.linear_regression.training.trainer import Trainer
from ml.logistic_regression.metrics.classification import select_threshold


def test_tree_separates_adjacent_floats_when_midpoint_rounds_up():
    # Между этими значениями нет представимого числа float.
    lower = np.nextafter(1.0, 0.0)
    x = np.array([[lower], [lower], [1.0], [1.0]])
    y = np.array([0, 0, 1, 1])

    tree = DecisionTreeClassifier().fit(x, y)

    np.testing.assert_array_equal(tree.predict(x), y)
    assert tree.decision_path(x[0])[0]["operator"] == "≤"


def test_non_finite_loss_stops_training():
    trainer = Trainer(LinearRegression(), MSELoss(), GradientDescent())
    with pytest.raises(ValueError, match="Обучение расходится"):
        trainer.fit(np.array([[1.0], [2.0]]), np.array([1.0, np.nan]))
    assert not trainer.model.is_fitted
    assert trainer.loss_history == []


def test_regression_metrics_for_predictions_worse_than_the_mean():
    actual = np.array([1, 3])
    predicted = np.array([1, 7])

    assert mae(actual, predicted) == 2
    assert mse(actual, predicted) == 8
    assert rmse(actual, predicted) == pytest.approx(8**0.5)
    assert r2(actual, predicted) == -7


def test_equal_f1_prefers_threshold_closest_to_half():
    labels = np.array([0, 1])
    probabilities = np.array([0.1, 0.4])
    assert select_threshold(labels, probabilities) == 0.4
