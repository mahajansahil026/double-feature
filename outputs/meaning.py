"""Small CPU-only sentence encoder. Viewer queries stay inside the app process."""
from collections import OrderedDict
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
import logging
from threading import Lock
from time import monotonic

import requests


MODEL = ("https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2/resolve/"
         "1110a243fdf4706b3f48f1d95db1a4f5529b4d41/")
ASSETS = {
    "tokenizer.json": "be50c3628f2bf5bb5e3a7f17b1f74611b2561a3a27eeab05e5aa30f411572037",
    "onnx/model_quint8_avx2.onnx": "b941bf19f1f1283680f449fa6a7336bb5600bdcd5f84d10ddc5cd72218a0fd21",
}


def asset(name):
    response = requests.get(MODEL + name, timeout=(4, 22))
    response.raise_for_status()
    data = response.content
    if sha256(data).hexdigest() != ASSETS[name]:
        raise ValueError("Unexpected model file")
    return data


class Encoder:
    def __init__(self):
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_buffer(asset("tokenizer.json"))
        self.tokenizer.enable_truncation(max_length=112)
        self.tokenizer.enable_padding()
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        options.inter_op_num_threads = 1
        options.enable_cpu_mem_arena = False
        self.model = ort.InferenceSession(asset("onnx/model_quint8_avx2.onnx"), options,
                                          providers=["CPUExecutionProvider"])
        self.documents = OrderedDict()
        self.lock = Lock()

    def encode(self, texts):
        import numpy as np

        vectors = []
        for offset in range(0, len(texts), 8):
            batch = [self.tokenizer.encode(t) for t in texts[offset:offset + 8]]
            size = max(len(item.ids) for item in batch)
            ids = np.zeros((len(batch), size), dtype=np.int64)
            mask = np.zeros_like(ids)
            for i, item in enumerate(batch):
                ids[i, :len(item.ids)] = item.ids
                mask[i, :len(item.ids)] = item.attention_mask
            output = self.model.run(["last_hidden_state"], {
                "input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)})[0]
            pooled = (output * mask[:, :, None].astype(np.float32)).sum(axis=1)
            pooled /= np.maximum(np.linalg.norm(pooled, axis=1, keepdims=True), 1e-9)
            vectors.extend(pooled)
        return np.asarray(vectors)

    def compare(self, prompts, descriptions):
        import numpy as np

        # Only public movie descriptions go into the shared, bounded vector cache.
        with self.lock:
            missing = list(dict.fromkeys(d for d in descriptions if d not in self.documents))
            if missing:
                self.documents.update(zip(missing, self.encode(missing)))
            matrix = np.stack([self.documents[d] for d in descriptions])
            for text in descriptions:
                self.documents.move_to_end(text)
            while len(self.documents) > 1800:
                self.documents.popitem(last=False)
            return (self.encode(prompts) @ matrix.T).tolist()


_loader = ThreadPoolExecutor(max_workers=1, thread_name_prefix="minilm-load")
_guard = Lock()
_future = None
_attempt = 0


def prepare():
    """Start a single lazy download while TMDB is retrieving candidates."""
    global _future, _attempt
    with _guard:
        if _future is None or (_future.done() and _future.exception() and monotonic() - _attempt > 90):
            _attempt = monotonic()
            _future = _loader.submit(Encoder)
        return _future


def similarity(job, prompts, descriptions):
    try:
        return job.result(timeout=16).compare(prompts, descriptions)
    except Exception as error:
        # A cold start or unsupported CPU should leave title/genre search usable.
        logging.getLogger(__name__).warning("Sentence encoder unavailable (%s)", type(error).__name__)
        return None
