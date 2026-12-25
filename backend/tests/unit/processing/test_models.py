"""Небольшие числовые примеры без PostgreSQL и внешних данных."""

import json
from types import SimpleNamespace
from zoneinfo import ZoneInfo

import numpy as np
import pytest

from backend.app.processing.errors import InvalidDataError
from backend.app.processing.regression import (
    explain, external_classification_metrics, predict_batch, restore_model, train_model,
)
from backend.app.processing.schemas import ExperimentRequest
from ml.data.preprocessing.transactions import split_indices, transform
from ml.decision_tree.models.decision_tree import DecisionTreeClassifier
from ml.linear_regression.losses.MAE import MAELoss
from ml.linear_regression.losses.MSE import MSELoss
from ml.linear_regression.losses.huber import HuberLoss
from ml.linear_regression.models.linear_regression import LinearRegression
from ml.linear_regression.optimizers.gradient_descent import GradientDescent
from ml.linear_regression.optimizers.mini_batch import MiniBatch
from ml.linear_regression.optimizers.SGD import SGD
from ml.linear_regression.regularization.L1Regularization import L1Regularization
from ml.linear_regression.regularization.L2Regularization import L2Regularization
from ml.linear_regression.training.trainer import Trainer
from ml.logistic_regression.losses.binary_cross_entropy import BinaryCrossEntropy
from ml.logistic_regression.metrics.classification import classification_metrics, select_threshold
from ml.logistic_regression.models.logistic_regression import LogisticRegression, sigmoid


@pytest.mark.parametrize("loss", [MSELoss(), MAELoss(), HuberLoss(), BinaryCrossEntropy((0.6, 3.0))])
def test_gradient_matches_change_in_loss(loss):
    labels = np.array([0, 1, 0])
    scores = np.array([0.75, -1.5, 2.0])
    # Сравниваем аналитическую производную с изменением при маленьком шаге.
    step = np.eye(3) * 1e-6
    numeric = [(loss.forward(labels, scores + dx) - loss.forward(labels, scores - dx)) / 2e-6 for dx in step]
    np.testing.assert_allclose(loss.gradient(labels, scores), numeric, atol=1e-7)


def test_linear_forward_and_backward():
    model = LinearRegression()
    x = np.array([[1.0, 2.0], [3.0, 4.0]])
    with pytest.raises(ValueError):
        model.predict(x)
    model.weights = np.array([2.0, -1.0])
    model.bias = 2.0
    np.testing.assert_allclose(model.predict(x), [2, 4])
    dw, db = model.backward(x, np.array([1.0, -2.0]))
    np.testing.assert_allclose(dw, [-5, -6])
    assert db == -1


@pytest.mark.parametrize("optimizer", [GradientDescent(0.1), SGD(0.05), MiniBatch(0.1, 3)])
def test_training_decreases_loss_and_repeats(optimizer):
    x = np.arange(-2, 3, dtype=float).reshape(-1, 1)
    y = 2 * x[:, 0] + 1
    trainer = Trainer(LinearRegression(), MSELoss(), optimizer, epochs=40)
    first = trainer.fit(x, y).copy()
    assert first[-1] < first[0] * 0.001
    np.testing.assert_allclose(trainer.model.predict(x), y, atol=0.01)
    assert trainer.fit(x, y) == first
    with pytest.raises(ValueError):
        trainer.fit(x, y[:3])


def test_penalties_and_invalid_batch_size():
    weights = np.array([-3.0, 0.0, 2.0])
    assert L1Regularization(0.5).forward(weights) == 2.5
    assert L2Regularization(0.5).forward(weights) == 3.25
    np.testing.assert_array_equal(L1Regularization(0.5).gradient(weights), [-0.5, 0, 0.5])
    np.testing.assert_array_equal(L2Regularization(0.5).gradient(weights), [-1.5, 0, 1])
    with pytest.raises(ValueError):
        MiniBatch(batch_size=0)


def test_sigmoid_and_log_loss_are_stable():
    scores = np.array([-1000.0, 0.0, 1000.0])
    np.testing.assert_allclose(sigmoid(scores), [0, 0.5, 1])
    assert np.isfinite(BinaryCrossEntropy().forward(np.array([1, 0, 0]), scores))
    model = LogisticRegression()
    model.weights = np.array([1.0])
    np.testing.assert_array_equal(model.predict(scores[:, None]), [0, 1, 1])


def test_classification_metrics_ties_and_absent_classes():
    y = np.array([0, 0, 1, 1])
    p = np.array([0.1, 0.5, 0.5, 0.9])
    scores = classification_metrics(y, p, 0.5)
    assert scores["tp"] == 2 and scores["fp"] == 1
    assert scores["precision"] == pytest.approx(2 / 3)
    assert scores["f1"] == 0.8 and scores["roc_auc"] == 0.875
    groups = [(0.1, 0, 1), (0.5, 1, 1), (0.9, 1, 0)]
    assert external_classification_metrics(groups, 0.5) == scores
    one_class = classification_metrics(np.zeros(4), p, 0.99)
    assert one_class["roc_auc"] is None
    assert one_class["precision"] == one_class["recall"] == one_class["f1"] == 0
    assert external_classification_metrics([], 0.5) == {}
    assert select_threshold(y, np.array([0.3, 0.74, 0.75, 0.9])) == 0.75


def test_gini_split_and_decision_path():
    x = np.array([[0, 9], [0, 9], [1, 9], [1, 9]])
    y = np.array([0, 0, 1, 1])
    tree = DecisionTreeClassifier(max_depth=1)
    assert tree.gini(0.5) == 0.5 and tree.gini(1) == 0
    assert tree.best_split(x, y) == (0, 0.5)
    tree.fit(x, y)
    np.testing.assert_array_equal(tree.predict(x), y)
    assert tree.decision_path(x[-1]) == [{"column": 0, "value": 1.0, "operator": ">", "threshold": 0.5}]
    for stopped in (DecisionTreeClassifier(min_samples_leaf=3), DecisionTreeClassifier(min_samples_split=5)):
        assert stopped.fit(x, y).decision_path(x[0]) == []
        np.testing.assert_allclose(stopped.predict_proba(x), 0.5)


def test_tree_input_validation():
    with pytest.raises(ValueError):
        DecisionTreeClassifier(max_depth=0)
    with pytest.raises(ValueError):
        DecisionTreeClassifier().predict(np.zeros((1, 1)))
    with pytest.raises(ValueError):
        DecisionTreeClassifier().fit(np.zeros((2, 2)), np.array([0]))
    with pytest.raises(ValueError):
        DecisionTreeClassifier().fit(np.zeros((2, 2)), np.array([1, 2]))


def rows_for_training():
    return [
        SimpleNamespace(source_row_number=i + 2, amount=i + 1, category="А" if i % 2 else "Б",
                        transaction_time=None, source_label=int(i % 5 == 0))
        for i in range(50)
    ]


@pytest.mark.parametrize("kind", ["linear_regression", "logistic_regression", "decision_tree"])
def test_reload_json_model_without_leakage(kind):
    rows = rows_for_training()
    data = ExperimentRequest(model_type=kind, auto_threshold=True, regularization="l2")
    result, samples = train_model(rows, data, ZoneInfo("UTC"))
    params = json.loads(json.dumps(result["parameters"], allow_nan=False))
    model = restore_model(kind, params)
    predicted = predict_batch(model, params, rows)
    assert np.isfinite(predicted).all() and len(predicted) == 50
    assert explain(model, params, rows[0])
    # Метка и тестовый выброс не должны менять обученные параметры.
    features = transform(rows, params["preprocessing"])
    for row in rows:
        row.source_label = 1 - row.source_label
    np.testing.assert_array_equal(transform(rows, params["preprocessing"]), features)
    for row in rows:
        row.source_label = 1 - row.source_label
        if samples[row.source_row_number] == "test":
            row.category = "Нет в обучении"
            row.amount = 999999
    changed, _ = train_model(rows, data, ZoneInfo("UTC"))
    assert changed["parameters"] == params


def test_missing_class_or_artifact_is_rejected():
    rows = rows_for_training()
    for row in rows:
        row.source_label = 0
    with pytest.raises(InvalidDataError, match="каждого класса"):
        train_model(rows, ExperimentRequest(model_type="decision_tree"), ZoneInfo("UTC"))
    with pytest.raises(InvalidDataError):
        restore_model("decision_tree", {"version": 999})


def test_seed_controls_stratified_split():
    rows = rows_for_training()
    train, test = split_indices(rows, True, 0.2, 42)
    assert len(set(train) & set(test)) == 0
    assert sum(rows[i].source_label for i in test) == 2
    assert not np.array_equal(test, split_indices(rows, True, 0.2, 7)[1])
