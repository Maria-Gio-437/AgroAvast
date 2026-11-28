import json
import time
from pathlib import Path
import torch
from ultralytics import YOLO


def run_training_and_evaluation():
    base_dir = Path(__file__).resolve().parent
    data_yaml = base_dir / "dataset_yolo26_pronto" / "data.yaml"
    runs_dir = base_dir / "runs"

    if not data_yaml.exists():
        raise FileNotFoundError(
            f"Arquivo data.yaml não encontrado em: {data_yaml}. "
            "Execute primeiro o prepare_dataset.py."
        )

    use_cuda = torch.cuda.is_available()
    device = 0 if use_cuda else "cpu"
    print(f"Dispositivo detectado para treinamento: {device}")

    # 1. Carregar pesos pré-treinados do YOLO26n (Transfer Learning)
    model = YOLO("yolo26n.pt")

    # 2. Treinamento com Freezing inicial, Data Augmentation e Early Stopping
    print("\nIniciando treinamento do modelo YOLO26n...")
    model.train(
        data=str(data_yaml),
        epochs=60,
        imgsz=640,
        batch=16 if use_cuda else 8,
        patience=15,          # Early Stopping
        freeze=10,            # Freezing inicial das primeiras camadas
        hsv_h=0.015,          # Data Augmentation de tonalidade
        hsv_s=0.5,            # Data Augmentation de saturação
        hsv_v=0.4,            # Data Augmentation de brilho
        fliplr=0.5,           # Espelhamento horizontal
        mosaic=1.0,           # Mosaic augmentation
        device=device,
        project=str(runs_dir),
        name="yolo26n_soybean",
        exist_ok=True,
    )

    # 3. Avaliar o melhor modelo salvo no conjunto de TESTE
    best_weights = runs_dir / "yolo26n_soybean" / "weights" / "best.pt"
    best_model = YOLO(str(best_weights))

    print("\nAvaliando métricas no conjunto de TESTE...")
    test_metrics = best_model.val(
        data=str(data_yaml),
        split="test",
        device=device,
        project=str(runs_dir),
        name="yolo26n_test_eval",
        exist_ok=True,
    )

    precision = float(test_metrics.box.mp)
    recall = float(test_metrics.box.mr)
    f1_score = (
        (2 * precision * recall) / (precision + recall)
        if (precision + recall) > 0
        else 0.0
    )
    map50 = float(test_metrics.box.map50)
    map50_95 = float(test_metrics.box.map)

    # Medir latência média (ms) do modelo original FP32
    test_images_dir = base_dir / "dataset_yolo26_pronto" / "images" / "test"
    sample_images = list(test_images_dir.glob("*.jpg"))[:30]

    pt_latency_ms = None
    if sample_images:
        # Aquecimento
        best_model.predict(str(sample_images[0]), verbose=False, device=device)
        start_time = time.perf_counter()
        for img_path in sample_images:
            best_model.predict(str(img_path), verbose=False, device=device)
        pt_latency_ms = ((time.perf_counter() - start_time) / len(sample_images)) * 1000

    # 4. Exportação e otimização em FP16
    print("\nExportando modelo otimizado em FP16 (ONNX)...")
    exported_path = None
    fp16_latency_ms = None
    try:
        exported_file = best_model.export(
            format="onnx",
            half=True,
            imgsz=640,
            device=device,
        )
        exported_path = str(exported_file)

        if sample_images and exported_path:
            fp16_model = YOLO(exported_path, task="detect")
            fp16_model.predict(str(sample_images[0]), verbose=False)
            start_time = time.perf_counter()
            for img_path in sample_images:
                fp16_model.predict(str(img_path), verbose=False)
            fp16_latency_ms = ((time.perf_counter() - start_time) / len(sample_images)) * 1000
    except Exception as export_error:
        print(f"[AVISO] Falha na exportação FP16 automática: {export_error}")

    # 5. Consolidar e salvar relatório de métricas
    report = {
        "weights_path": str(best_weights),
        "exported_fp16_path": exported_path,
        "device": str(device),
        "metrics_test_set": {
            "precision": round(precision, 4),
            "recall": round(recall, 4),
            "f1_score": round(f1_score, 4),
            "mAP50": round(map50, 4),
            "mAP50_95": round(map50_95, 4),
        },
        "performance_ms_per_image": {
            "pytorch_fp32_ms": round(pt_latency_ms, 2) if pt_latency_ms else None,
            "exported_fp16_ms": round(fp16_latency_ms, 2) if fp16_latency_ms else None,
        },
    }

    report_json_path = base_dir / "metrics_report.json"
    with open(report_json_path, "w", encoding="utf-8") as f:
        json.dump(report, f, indent=4, ensure_ascii=False)

    print("\n========== RELATÓRIO DE AVALIAÇÃO (TESTE) ==========")
    print(f"Precision  : {precision:.4f}")
    print(f"Recall     : {recall:.4f}")
    print(f"F1-score   : {f1_score:.4f}")
    print(f"mAP@50     : {map50:.4f}")
    print(f"mAP@50-95  : {map50_95:.4f}")
    if pt_latency_ms:
        print(f"Latência PT: {pt_latency_ms:.2f} ms/imagem")
    if fp16_latency_ms:
        print(f"Latência FP16: {fp16_latency_ms:.2f} ms/imagem")
    print(f"Relatório salvo em: {report_json_path}")
    print("====================================================")


if __name__ == "__main__":
    run_training_and_evaluation()