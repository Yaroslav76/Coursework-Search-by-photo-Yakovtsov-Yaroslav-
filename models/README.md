# MobileNetV2 для PhotoMeta

В этой папке находится неизменённая модель `mobilenetv2-12.onnx` из ONNX Model Zoo и таблица классов ImageNet в порядке индексов модели.

- [Карточка модели и веса](https://huggingface.co/onnxmodelzoo/mobilenetv2-12)
- [Таблица классов](https://github.com/onnx/models/blob/main/validated/vision/classification/synset.txt)
- [Лицензия Apache 2.0](LICENSE)

SHA-256 модели — `c0c3f76d93fa3fd6580652a45618618a220fced18babf65774ed169de0432ad5`.

PhotoMeta приводит ориентированное по EXIF изображение к центральной области 224 × 224, нормализует каналы RGB и запускает модель через ONNX Runtime на CPU. Из оценок 1000 классов рассчитываются относительные веса (softmax), интерфейс показывает три наибольших. Эти веса отражают выбор между известными модели классами. Даже большая оценка может принадлежать ошибочному варианту.
