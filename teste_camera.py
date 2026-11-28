import time
from collections import defaultdict
from pathlib import Path
import cv2
from ultralytics import YOLO

# ================= CONFIGURAÇÕES =================
BASE_DIR = Path(__file__).resolve().parent
MODEL_PATH = BASE_DIR / "runs" / "yolo26n_soybean" / "weights" / "best.onnx"

CAMERA_INDEX = 1          # Tente 0, 1 ou 2 até abrir a câmera do celular
CONF_INICIAL = 0.45       # Baseado no pico da sua curva F1 (0.455)
FRAMES_CONFIRMACAO = 6    # Quantos frames seguidos para confirmar a praga
# =================================================


def main():
    if not MODEL_PATH.exists():
        raise FileNotFoundError(f"Modelo não encontrado em: {MODEL_PATH}")

    print(f"Carregando modelo ONNX: {MODEL_PATH}")
    model = YOLO(str(MODEL_PATH), task="detect")

    cap = cv2.VideoCapture(CAMERA_INDEX)
    if not cap.isOpened():
        raise RuntimeError(
            f"Não foi possível abrir a câmera no índice {CAMERA_INDEX}. "
            "Verifique o app USB (DroidCam/Iriun) ou teste outro índice (0, 1, 2)."
        )

    conf_atual = CONF_INICIAL
    contagem_consecutiva = defaultdict(int)
    prev_time = time.perf_counter()

    print("\nCâmera aberta! Comandos na janela de vídeo:")
    print("  [+] Aumentar confiança (+0.05)")
    print("  [-] Diminuir confiança (-0.05)")
    print("  [q] Sair\n")

    while True:
        ret, frame = cap.read()
        if not ret:
            print("Falha ao capturar frame.")
            break

        # Inferência com o modelo FP16 exportado
        results = model.predict(frame, imgsz=640, conf=conf_atual, verbose=False)
        res = results[0]

        # Classes detectadas neste frame
        classes_no_frame = set()
        if res.boxes is not None and len(res.boxes) > 0:
            for cls_id in res.boxes.cls.tolist():
                classes_no_frame.add(model.names[int(cls_id)])

        # Atualiza contador de frames consecutivos
        confirmadas = []
        for nome_classe in set(contagem_consecutiva.keys()) | classes_no_frame:
            if nome_classe in classes_no_frame:
                contagem_consecutiva[nome_classe] += 1
                if contagem_consecutiva[nome_classe] >= FRAMES_CONFIRMACAO:
                    confirmadas.append(nome_classe)
            else:
                contagem_consecutiva[nome_classe] = 0

        # Desenha as caixas padrão do YOLO
        annotated = res.plot()

        # Calcula FPS
        now = time.perf_counter()
        fps = 1.0 / max(now - prev_time, 1e-6)
        prev_time = now

        # HUD informativo no topo da tela
        cv2.putText(
            annotated,
            f"FPS: {fps:.1f} | conf: {conf_atual:.2f} | Min frames: {FRAMES_CONFIRMACAO}",
            (10, 30),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            (0, 255, 255),
            2,
        )

        status_txt = f"CONFIRMADA: {', '.join(confirmadas)}" if confirmadas else "Aguardando confirmacao..."
        cor_status = (0, 255, 0) if confirmadas else (200, 200, 200)
        cv2.putText(
            annotated,
            status_txt,
            (10, 62),
            cv2.FONT_HERSHEY_SIMPLEX,
            0.7,
            cor_status,
            2,
        )

        cv2.imshow("Teste Camera USB - PragaSoja (YOLO26n ONNX)", annotated)

        key = cv2.waitKey(1) & 0xFF
        if key == ord("q"):
            break
        elif key in (ord("+"), ord("=")):
            conf_atual = min(0.95, round(conf_atual + 0.05, 2))
        elif key in (ord("-"), ord("_")):
            conf_atual = max(0.10, round(conf_atual - 0.05, 2))

    cap.release()
    cv2.destroyAllWindows()


if __name__ == "__main__":
    main()