"""Multilingual E5, one unpadded sentence at a time on CPU."""

import asyncio
import threading
from functools import lru_cache

from .weights import MODEL_DIR, prepare

_lock = threading.Lock()


@lru_cache(maxsize=1)
def _load():
    import onnxruntime as rt
    from tokenizers import Tokenizer

    rt.disable_telemetry_events()
    prepare()
    options = rt.SessionOptions()
    options.intra_op_num_threads = 2
    options.inter_op_num_threads = 1
    options.log_severity_level = 3
    tokenizer = Tokenizer.from_file(MODEL_DIR / "tokenizer.json").compile()
    model = rt.InferenceSession(
        str(MODEL_DIR / "model_quantized.onnx"),
        sess_options=options,
        providers=["CPUExecutionProvider"],
    )
    return tokenizer, model


def _encode(sentence: str) -> list[float]:
    import numpy as np
    from tokenizers import Truncation

    with _lock:
        tokenizer, model = _load()
        tokens = tokenizer.encode(sentence, truncation=Truncation(max_length=256))
        hidden = model.run(
            None,
            {
                "input_ids": np.asarray([tokens.ids], dtype=np.int64),
                "attention_mask": np.asarray([tokens.attention_mask], dtype=np.int64),
                "token_type_ids": np.asarray([tokens.type_ids], dtype=np.int64),
            },
        )[0]
    vector = hidden[0].mean(axis=0)
    norm = np.linalg.norm(vector)
    if vector.shape != (384,) or not np.isfinite(norm) or norm == 0:
        raise ValueError("Invalid embedding")
    return (vector / norm).tolist()


async def embed(sentence: str, *, query: bool) -> list[float]:
    prefix = "query: " if query else "passage: "
    return await asyncio.to_thread(_encode, prefix + sentence)
