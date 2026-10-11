"""Small GRU lap-time model (Keras functional API).

Two inputs: a sequence of the previous SEQ_LEN valid laps (GRU encoder) and a
context vector describing the target lap (dense branch). Kept deliberately
small (~5k parameters) because the dataset has only a few thousand sequences.
"""

from __future__ import annotations

import keras
from keras import layers


def build_gru_model(seq_len: int, n_step: int, n_ctx: int, *, gru_units: int = 32,
                    dense_units: int = 32, dropout: float = 0.2, learning_rate: float = 1e-3,
                    huber_delta: float = 1.0) -> keras.Model:
    seq_in = keras.Input(shape=(seq_len, n_step), name="sequence")
    ctx_in = keras.Input(shape=(n_ctx,), name="context")

    x = layers.GRU(gru_units, name="gru_encoder")(seq_in)
    c = layers.Dense(16, activation="relu", name="context_dense")(ctx_in)
    h = layers.Concatenate(name="merge")([x, c])
    h = layers.Dense(dense_units, activation="relu", name="head_dense")(h)
    h = layers.Dropout(dropout, name="head_dropout")(h)
    out = layers.Dense(1, name="delta_scaled")(h)

    model = keras.Model(inputs={"sequence": seq_in, "context": ctx_in}, outputs=out,
                        name="apex_gru_laptime")
    # Huber loss limits the influence of the few remaining anomalous laps.
    model.compile(optimizer=keras.optimizers.Adam(learning_rate),
                  loss=keras.losses.Huber(delta=huber_delta), metrics=["mae"])
    return model
