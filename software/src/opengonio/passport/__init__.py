"""Material passport: small neural networks, written from scratch with NumPy, that turn a run of the
gonioreflectometer into a description of the material and say where to measure next.

    network.py    the network: forward pass, backpropagation, three kinds of output, text weight files
    train.py      mini-batch stochastic gradient descent with early stopping
    halfdiff.py   the three angles the network sees (Rusinkiewicz half and difference angles)
    ensemble.py   stage 1: five networks on one run; their mean is the model, their spread the uncertainty
    planner.py    stage 2: the next directions to measure, from that uncertainty (plans/active.py runs it as a capture)
    features.py   fixed formulas on a standard grid of directions: gloss share, peak, highlight half-width, finish level
    describe.py   stage 6: one sentence in plain words
    passport.py   passport.json for a run, and the change between two passports
    card.py       the passport as one printable page (card.html)

The design and what is built so far: wiki/src/Material-passport.md. The website page docs/network.html walks through
the same mathematics by hand. SPDX-License-Identifier: GPL-3.0-or-later
"""
