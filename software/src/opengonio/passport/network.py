"""A fully connected network, from scratch.

One weight matrix per layer after the input. Row j holds every weight into neuron j; column 0 is that neuron's bias
weight, which multiplies a constant input of 1, so there is no separate bias vector:

    z = W [1, x]        a = f(z)        (hidden layers: f = tanh, sigmoid, ReLU or leaky ReLU)

The last layer is one of
    linear    a number per output (reflectance);   error = sum (y - t)^2 / 2
    softmax   one class out of several;            error = -sum w_c t_c log y_c   (cross-entropy, optional class weights)
    sigmoid   several yes/no answers;              error = -sum t log y + (1 - t) log(1 - y)
and for all three the error signal that starts the backward pass is simply y - t (times the class weight for softmax).

Backward, layer by layer from the output:
    gradient of W  = delta [1, x]^T                     (averaged over the batch)
    delta before   = (W without its bias column)^T delta * f'(z)
"""
from __future__ import annotations

from pathlib import Path

import numpy as np

ACTIVATIONS = ("tanh", "sigmoid", "relu", "leaky_relu")
OUTPUTS = ("linear", "softmax", "sigmoid")
LEAK = 0.01                                    # slope of leaky ReLU below zero


def activate(z: np.ndarray, name: str) -> np.ndarray:
    if name == "tanh":
        return np.tanh(z)
    if name == "sigmoid":
        return 1.0 / (1.0 + np.exp(-z))
    if name == "relu":
        return np.maximum(z, 0.0)
    return np.where(z > 0, z, LEAK * z)


def slope(a: np.ndarray, name: str) -> np.ndarray:
    """f'(z), written with the neuron's output a = f(z)."""
    if name == "tanh":
        return 1.0 - a * a
    if name == "sigmoid":
        return a * (1.0 - a)
    return np.where(a > 0, 1.0, 0.0 if name == "relu" else LEAK)


class Network:
    def __init__(self, layer_sizes, activation: str = "tanh", seed: int = 0, output: str = "linear", class_weights=None):
        if activation not in ACTIVATIONS or output not in OUTPUTS:
            raise ValueError(f"activation is one of {ACTIVATIONS}, output one of {OUTPUTS}")
        self.layer_sizes, self.activation, self.seed, self.output = [int(n) for n in layer_sizes], activation, int(seed), output
        self.class_weights = None if class_weights is None else np.asarray(class_weights, float)
        self.input_mean = self.input_std = None
        self.target_mean = self.target_std = None      # if set, the network predicts (target - mean) / std
        self.target_scale = 1.0                        # reflectance was multiplied by this before the logarithm
        self.target = "none"                    # "log1p": the network predicts log(1 + reflectance)
        rng = np.random.default_rng(seed)
        self.weights = []
        for n_in, n_out in zip(self.layer_sizes, self.layer_sizes[1:]):
            # Xavier for tanh and sigmoid, He for the ReLUs: the spread that keeps signals the same size from layer to layer
            spread = np.sqrt(2.0 / n_in) if "relu" in activation else np.sqrt(2.0 / (n_in + n_out))
            w = np.zeros((n_out, n_in + 1))
            w[:, 1:] = rng.normal(0.0, spread, (n_out, n_in))
            self.weights.append(w)

    @property
    def count(self) -> int:
        return sum(w.size for w in self.weights)

    def forward(self, X) -> np.ndarray:
        """Outputs for inputs of shape (rows, layer_sizes[0]). Keeps every layer's input and output for the backward pass."""
        x = np.asarray(X, float)
        self.inputs, self.outputs = [], []
        for k, w in enumerate(self.weights):
            xb = np.hstack([np.ones((len(x), 1)), x])               # [1, x]
            z = xb @ w.T
            if k < len(self.weights) - 1:
                x = activate(z, self.activation)
            elif self.output == "softmax":
                e = np.exp(z - z.max(1, keepdims=True))
                x = e / e.sum(1, keepdims=True)
            elif self.output == "sigmoid":
                x = 1.0 / (1.0 + np.exp(-z))
            else:
                x = z
            self.inputs.append(xb)
            self.outputs.append(x)
        return x

    def _errors(self, y, t) -> np.ndarray:
        if self.output == "linear":
            return 0.5 * ((y - t) ** 2).sum(1)
        tiny = 1e-12
        if self.output == "softmax":
            w = 1.0 if self.class_weights is None else self.class_weights
            return -(w * t * np.log(y + tiny)).sum(1)
        return -(t * np.log(y + tiny) + (1 - t) * np.log(1 - y + tiny)).sum(1)

    def error(self, X, T) -> float:
        """Mean error over the rows."""
        return float(self._errors(self.forward(X), np.asarray(T, float)).mean())

    def gradients(self, X, T) -> list[np.ndarray]:
        """d(mean error)/d(weight) for every weight: the chain rule, from the output back to the input."""
        t = np.asarray(T, float)
        y = self.forward(X)
        if self.output == "softmax" and self.class_weights is not None:
            delta = (self.class_weights * t).sum(1, keepdims=True) * y - self.class_weights * t
        else:
            delta = y - t
        grads = [None] * len(self.weights)
        for k in range(len(self.weights) - 1, -1, -1):
            grads[k] = delta.T @ self.inputs[k] / len(y)
            if k:
                delta = (delta @ self.weights[k][:, 1:]) * slope(self.outputs[k - 1], self.activation)
        return grads

    def step(self, grads, rate: float) -> None:
        """Gradient descent: move every weight a little against its gradient."""
        for k, g in enumerate(grads):
            self.weights[k] = self.weights[k] - rate * g

    def backpropagation(self, X, T, rate: float) -> float:
        """One training step on one batch. Returns the batch's error before the step."""
        grads = self.gradients(X, T)
        err = float(self._errors(self.outputs[-1], np.asarray(T, float)).mean())
        self.step(grads, rate)
        return err

    # -- text files: 17 significant digits bring a double back exactly ---------------------------------------------
    def save(self, path) -> None:
        num = lambda v: " ".join(f"{x:.17g}" for x in np.atleast_1d(v))     # noqa: E731
        lines = ["opengonio network 1", f"layers: {' '.join(map(str, self.layer_sizes))}", f"activation: {self.activation}",
                 f"output: {self.output}", f"seed: {self.seed}", f"target: {self.target}",
                 f"input_mean: {'none' if self.input_mean is None else num(self.input_mean)}",
                 f"input_std: {'none' if self.input_std is None else num(self.input_std)}",
                 f"target_mean: {'none' if self.target_mean is None else num(self.target_mean)}",
                 f"target_std: {'none' if self.target_std is None else num(self.target_std)}",
                 f"target_scale: {self.target_scale:.17g}",
                 f"class_weights: {'none' if self.class_weights is None else num(self.class_weights)}"]
        for k, w in enumerate(self.weights):
            lines.append(f"weights {k}: {w.shape[0]} neurons x {w.shape[1]} (bias first)")
            lines += [num(row) for row in w]
        Path(path).write_text("\n".join(lines) + "\n", encoding="utf-8")

    @classmethod
    def load(cls, path) -> "Network":
        lines = Path(path).read_text(encoding="utf-8").splitlines()
        if not lines or lines[0] != "opengonio network 1":
            raise ValueError(f"{Path(path).name}: not a network file")
        head, at = {}, 1
        while at < len(lines) and not lines[at].startswith("weights "):
            key, _, value = lines[at].partition(": ")
            head[key] = value
            at += 1
        arr = lambda s: None if s == "none" else np.array([float(x) for x in s.split()])     # noqa: E731
        net = cls([int(x) for x in head["layers"].split()], head["activation"], int(head["seed"]), head["output"], arr(head["class_weights"]))
        net.target, net.input_mean, net.input_std = head["target"], arr(head["input_mean"]), arr(head["input_std"])
        net.target_mean, net.target_std = arr(head["target_mean"]), arr(head["target_std"])
        net.target_scale = float(head.get("target_scale", 1.0))
        weights = []
        while at < len(lines):
            n = int(lines[at].split(": ")[1].split()[0])
            weights.append(np.array([[float(x) for x in row.split()] for row in lines[at + 1: at + 1 + n]]))
            at += 1 + n
        if [w.shape for w in weights] != [w.shape for w in net.weights]:
            raise ValueError(f"{Path(path).name}: weight matrices do not match the layer sizes")
        net.weights = weights
        return net
