# Benchmark de latence — german-credit, modèle v7

1000 appels par backend, après 10 appels de chauffe · x86_64 · Python 3.12.3

| Backend | P50 (ms) | P95 (ms) | P99 (ms) |
|---|---|---|---|
| sklearn_pipeline | 10.458 | 17.644 | 34.515 |
| onnx_python | 0.147 | 0.513 | 0.947 |
| onnx_batch_100 | 0.738 | 1.384 | 2.434 |

Accélération ONNX vs scikit-learn (P50, 1 ligne) : x71.2
