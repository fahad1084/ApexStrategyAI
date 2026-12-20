"""Export the trained Keras GRU to ONNX so the API can serve it without TensorFlow.

Writes ml/artifacts/model.onnx and checks that ONNX Runtime reproduces the Keras
outputs on random inputs (fails if the largest difference exceeds --tolerance).
Needs the dev requirements (TensorFlow, tf2onnx, onnxruntime).

Examples:
    python ml/scripts/export_onnx.py
    python ml/scripts/export_onnx.py --artifacts ml/artifacts_expanded
"""

from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

import _bootstrap  # noqa: F401
from _bootstrap import REPO_ROOT

ONNX_OPSET = 17


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--artifacts", default=str(REPO_ROOT / "ml" / "artifacts"))
    p.add_argument("--tolerance", type=float, default=1e-4, help="max allowed |keras - onnx| on scaled outputs")
    args = p.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")

    artifacts = Path(args.artifacts)
    if not (artifacts / "model.keras").exists():
        logging.error("No model.keras in %s; train the model first", artifacts)
        return 1

    import keras  # noqa: PLC0415 (heavy imports only when the script runs)
    import numpy as np  # noqa: PLC0415
    import onnxruntime as ort  # noqa: PLC0415
    import tensorflow as tf  # noqa: PLC0415
    import tf2onnx  # noqa: PLC0415

    model = keras.models.load_model(artifacts / "model.keras", compile=False)
    by_name = {t.name: t for t in model.inputs}
    seq, ctx = by_name["sequence"], by_name["context"]
    signature = (
        tf.TensorSpec((None, *seq.shape[1:]), tf.float32, name="sequence"),
        tf.TensorSpec((None, *ctx.shape[1:]), tf.float32, name="context"),
    )

    @tf.function(input_signature=signature)
    def serve(sequence, context):
        return model({"sequence": sequence, "context": context}, training=False)

    out_path = artifacts / "model.onnx"
    tf2onnx.convert.from_function(serve, input_signature=signature, opset=ONNX_OPSET, output_path=str(out_path))
    logging.info("Wrote %s (%.1f KB)", out_path, out_path.stat().st_size / 1024)

    rng = np.random.default_rng(0)
    xs = rng.normal(size=(256, *seq.shape[1:])).astype(np.float32)
    xc = rng.normal(size=(256, *ctx.shape[1:])).astype(np.float32)
    expected = np.asarray(model.predict_on_batch({"sequence": xs, "context": xc})).reshape(-1)
    session = ort.InferenceSession(str(out_path), providers=["CPUExecutionProvider"])
    got = np.asarray(session.run(None, {"sequence": xs, "context": xc})[0]).reshape(-1)
    max_diff = float(np.max(np.abs(expected - got)))
    logging.info("Parity on 256 random inputs: max |keras - onnx| = %.2e (tolerance %.0e)", max_diff, args.tolerance)
    if max_diff > args.tolerance:
        logging.error("ONNX output differs from Keras beyond tolerance")
        return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
