"""Training: mini-batch stochastic gradient descent (SGD) with early stopping.

    every epoch:  shuffle the training rows, cut them into batches, one backpropagation step per batch
                  then measure the error on rows the network never trains on (validation)
    keep the weights of the epoch with the lowest validation error
    stop when `patience` epochs in a row brought no new lowest value, or after `epochs`
"""
from __future__ import annotations

import numpy as np

from .network import Network


def train(net: Network, X, T, Xv, Tv, rate: float = 0.05, batch: int = 32, epochs: int = 150, patience: int = 10, seed: int = 0) -> dict:
    X, T = np.asarray(X, float), np.asarray(T, float)
    rng = np.random.default_rng(seed)
    log = {"training": [], "validation": []}
    best, best_weights, since = np.inf, [w.copy() for w in net.weights], 0
    stopped = "epochs"
    for _ in range(epochs):
        order = rng.permutation(len(X))
        errs = [net.backpropagation(X[order[i:i + batch]], T[order[i:i + batch]], rate) for i in range(0, len(X), batch)]
        val = net.error(Xv, Tv)
        log["training"].append(float(np.mean(errs)))
        log["validation"].append(val)
        if val < best:
            best, best_weights, since = val, [w.copy() for w in net.weights], 0
        else:
            since += 1
            if since >= patience:
                stopped = "patience"
                break
    net.weights = best_weights
    return {**log, "best_epoch": int(np.argmin(log["validation"])) + 1, "stopped": stopped}
