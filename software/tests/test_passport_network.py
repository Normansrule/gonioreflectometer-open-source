"""Material passport, the network itself: written from scratch with NumPy, no machine-learning library.

The finite-difference check is the proof that the backward pass is the derivative of the forward pass: nudge one
weight, see how the error moves, compare with what backpropagation says."""
import numpy as np
import pytest

from opengonio.passport import halfdiff
from opengonio.passport.network import ACTIVATIONS, Network
from opengonio.passport.train import train


def _numeric(net, X, T, eps=1e-6):
    out = []
    for w in net.weights:
        g = np.zeros_like(w)
        for idx in np.ndindex(*w.shape):
            keep = w[idx]
            w[idx] = keep + eps
            up = net.error(X, T)
            w[idx] = keep - eps
            down = net.error(X, T)
            w[idx] = keep
            g[idx] = (up - down) / (2 * eps)
        out.append(g)
    return out


def test_same_seed_same_weights_and_the_bias_column_starts_at_zero():
    a, b, c = Network([3, 8, 6, 3], seed=7), Network([3, 8, 6, 3], seed=7), Network([3, 8, 6, 3], seed=8)
    assert [w.shape for w in a.weights] == [(8, 4), (6, 9), (3, 7)] and a.count == 107
    assert all(np.array_equal(x, y) for x, y in zip(a.weights, b.weights)) and not np.array_equal(a.weights[0], c.weights[0])
    assert all((w[:, 0] == 0).all() and (w[:, 1:] != 0).all() for w in a.weights)


@pytest.mark.parametrize("activation", ACTIVATIONS)
@pytest.mark.parametrize("output", ["linear", "softmax", "sigmoid"])
def test_backpropagation_matches_finite_differences(activation, output):
    rng = np.random.default_rng(3)
    net = Network([3, 5, 4, 3], activation, seed=11, output=output)
    for w in net.weights:
        w[:, 0] = rng.normal(0, 0.3, len(w))                       # biases away from zero, so their gradients are tested too
    X = rng.normal(size=(6, 3))
    T = {"linear": rng.normal(size=(6, 3)), "softmax": np.eye(3)[rng.integers(0, 3, 6)],
         "sigmoid": rng.integers(0, 2, (6, 3)).astype(float)}[output]
    for got, want in zip(net.gradients(X, T), _numeric(net, X, T)):
        assert np.allclose(got, want, atol=1e-6, rtol=1e-4)


def test_class_weights_enter_the_error_and_its_gradient():
    rng = np.random.default_rng(4)
    net = Network([3, 4, 3], seed=2, output="softmax", class_weights=[1.0, 4.0, 0.5])
    X, T = rng.normal(size=(8, 3)), np.eye(3)[rng.integers(0, 3, 8)]
    plain = Network([3, 4, 3], seed=2, output="softmax")
    assert net.error(X, T) != plain.error(X, T)
    for got, want in zip(net.gradients(X, T), _numeric(net, X, T)):
        assert np.allclose(got, want, atol=1e-6, rtol=1e-4)


def test_outputs_of_the_class_heads_are_probabilities():
    X = np.random.default_rng(5).normal(size=(10, 3))
    p = Network([3, 6, 4], seed=1, output="softmax").forward(X)
    assert np.allclose(p.sum(1), 1) and (p > 0).all()
    q = Network([3, 6, 2], seed=1, output="sigmoid").forward(X)
    assert ((q > 0) & (q < 1)).all()


def test_saved_weights_come_back_bit_for_bit(tmp_path):
    net = Network([3, 8, 6, 1], "leaky_relu", seed=511)
    net.input_mean, net.input_std, net.target = np.array([0.1, 0.2, 0.3]), np.array([1.0, 2.0, 3.0]), "log1p"
    net.save(tmp_path / "w.txt")
    back = Network.load(tmp_path / "w.txt")
    assert back.layer_sizes == [3, 8, 6, 1] and back.activation == "leaky_relu" and back.seed == 511 and back.target == "log1p"
    assert all(np.array_equal(a, b) for a, b in zip(net.weights, back.weights)) and np.array_equal(back.input_std, net.input_std)
    assert "107" not in (tmp_path / "w.txt").read_text(encoding="utf-8").splitlines()[0]          # a text file a person can read
    (tmp_path / "bad.txt").write_text("hello\n", encoding="utf-8")
    with pytest.raises(ValueError, match="not a network file"):
        Network.load(tmp_path / "bad.txt")


def test_one_step_against_the_gradient_lowers_the_error():
    rng = np.random.default_rng(6)
    net, X = Network([3, 6, 4, 1], seed=3), rng.normal(size=(32, 3))
    T = np.sin(X[:, :1]) + 0.5 * X[:, 1:2]
    before = net.error(X, T)
    net.step(net.gradients(X, T), 0.05)
    assert net.error(X, T) < before


def test_training_learns_a_curve_stops_early_and_keeps_the_best_weights():
    rng = np.random.default_rng(7)
    X = rng.uniform(-2, 2, (600, 3))
    T = np.tanh(2 * X[:, :1]) + 0.3 * X[:, 1:2] * X[:, 2:3]
    net = Network([3, 8, 6, 1], seed=511)
    start = net.error(X[400:], T[400:])
    log = train(net, X[:400], T[:400], X[400:], T[400:], rate=0.05, batch=16, epochs=150, patience=10, seed=511)
    best = min(log["validation"])
    assert best < 0.05 * start and np.isclose(net.error(X[400:], T[400:]), best)       # the weights of the best epoch, not the last
    assert log["best_epoch"] == int(np.argmin(log["validation"])) + 1 and len(log["validation"]) <= 150
    assert log["stopped"] in ("patience", "epochs") and (log["stopped"] == "epochs" or len(log["validation"]) == log["best_epoch"] + 10)
    again = Network([3, 8, 6, 1], seed=511)
    assert train(again, X[:400], T[:400], X[400:], T[400:], rate=0.05, batch=16, epochs=150, patience=10, seed=511) == log   # same seed, same run


def test_half_and_difference_angles():
    deg = np.radians
    th, td, pd = halfdiff.encode(deg([30.0]), deg([0.0]), deg([30.0]), deg([180.0]))      # mirror pair
    assert np.allclose([th, td], [[0.0], [deg(30.0)]], atol=1e-9)
    th, td, pd = halfdiff.encode(deg([40.0]), deg([25.0]), deg([40.0]), deg([25.0]))      # light and camera together
    assert np.allclose([th, td], [[deg(40.0)], [0.0]], atol=1e-7)
    rng = np.random.default_rng(8)
    a = np.stack([rng.uniform(0, 1.4, 50), rng.uniform(-3, 3, 50), rng.uniform(0, 1.4, 50), rng.uniform(-3, 3, 50)], 1)
    one = np.stack(halfdiff.encode(*a.T), 1)
    turned = np.stack(halfdiff.encode(a[:, 0], a[:, 1] + 0.7, a[:, 2], a[:, 3] + 0.7), 1)   # turn the sample under both
    swapped = np.stack(halfdiff.encode(a[:, 2], a[:, 3], a[:, 0], a[:, 1]), 1)             # exchange light and camera
    assert np.allclose(one, turned, atol=1e-7) and np.allclose(one, swapped, atol=1e-7)
    assert (one[:, 2] >= 0).all() and (one[:, 2] < np.pi + 1e-9).all()
    wi, wo = halfdiff.decode(*one.T)                                                       # and back, up to the turn about the normal
    again = np.stack(halfdiff.encode(*halfdiff.angles(wi), *halfdiff.angles(wo)), 1)
    assert np.allclose(one, again, atol=1e-6)
