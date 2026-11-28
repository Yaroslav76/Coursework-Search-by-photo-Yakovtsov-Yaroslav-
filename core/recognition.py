"""Suggest ImageNet classes from the pixels of one local photo."""

from functools import lru_cache
from pathlib import Path

from PIL import Image, ImageOps

from core.metadata import open_photo

MODEL_DIR = Path(__file__).resolve().parents[1] / "models"
MODEL_FILE = MODEL_DIR / "mobilenetv2-12.onnx"
LABELS_FILE = MODEL_DIR / "synset.txt"

#поиск
class RecognitionUnavailable(RuntimeError):
    """The optional recognition dependencies or model could not be loaded."""


@lru_cache(maxsize=1)
def load_classifier():
    try:
        import numpy as np
        import onnxruntime as ort
    except ImportError as exc:
        raise RecognitionUnavailable(
            "Установите зависимости из requirements-recognition.txt и перезапустите PhotoMeta."
        ) from exc

    try:
        labels = [line.split(" ", 1)[1].split(", ", 1)[0]
                  for line in LABELS_FILE.read_text(encoding="utf-8").splitlines()]
        if len(labels) != 1000:
            raise ValueError("Invalid number of ImageNet labels")
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        session = ort.InferenceSession(
            str(MODEL_FILE), sess_options=options, providers=["CPUExecutionProvider"]
        )
    except Exception as exc:  # ONNX Runtime raises several native exception types.
        raise RecognitionUnavailable(
            "Не удалось загрузить MobileNetV2. Проверьте папку models в исходном проекте."
        ) from exc
    return np, session, session.get_inputs()[0].name, labels


def recognize_photo(data):
    np, session, input_name, labels = load_classifier()
    with open_photo(data) as image:
        oriented = ImageOps.exif_transpose(image).convert("RGB")
        resized = ImageOps.fit(oriented, (224, 224), method=Image.Resampling.BILINEAR)
        pixels = np.asarray(resized, dtype=np.float32) / 255.0

    mean = np.array([0.485, 0.456, 0.406], dtype=np.float32)
    deviation = np.array([0.229, 0.224, 0.225], dtype=np.float32)
    tensor = ((pixels - mean) / deviation).transpose(2, 0, 1)[None]

    try:
        (output,) = session.run(None, {input_name: np.ascontiguousarray(tensor)})
    except Exception as exc:
        raise RecognitionUnavailable("Модель не смогла обработать изображение.") from exc

    scores = output[0]
    if scores.shape != (len(labels),) or not np.isfinite(scores).all():
        raise RecognitionUnavailable("Модель вернула некорректный результат.")
    weights = np.exp(scores - scores.max())
    weights /= weights.sum()
    return {
        "predictions": [
            {"label": labels[index], "score": float(weights[index])}
            for index in weights.argsort()[-3:][::-1]
        ]
    }
