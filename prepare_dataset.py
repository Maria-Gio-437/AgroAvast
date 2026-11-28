import os
import shutil
import random
from pathlib import Path
from collections import Counter, defaultdict

def organize_insect12c_for_yolo(
    source_dir: str,
    output_dir: str,
    background_dir: str = None,
    train_ratio: float = 0.70,
    val_ratio: float = 0.15,
    test_ratio: float = 0.15,
    seed: int = 42
):
    random.seed(seed)

    class_names = [
        "Anticarsia_gemmatalis",
        "Coccinellidae",
        "Diabrotica_speciosa",
        "Edessa_meditabunda",
        "Euschistus_heros_adulto",
        "Euschistus_heros_ninfa",
        "Gastropoda",
        "Lagria_villosa",
        "Nezara_viridula_adulto",
        "Nezara_viridula_ninfa",
        "Rhammatocerus_schistocercoides",
        "Spodoptera_albula",
    ]

    # 1. Coletar todos os pares válidos (.jpg + .txt) ignorando os .xml
    valid_samples = []
    class_frequency = Counter()

    for filename in sorted(os.listdir(source_dir)):
        if not filename.endswith(".txt") or filename == "classes.txt":
            continue

        base_name = os.path.splitext(filename)[0]
        txt_path = os.path.join(source_dir, filename)
        img_path = os.path.join(source_dir, f"{base_name}.jpg")

        if not os.path.exists(img_path):
            continue

        with open(txt_path, "r", encoding="utf-8") as f:
            lines = [line.strip() for line in f if line.strip()]

        present_classes = list({int(line.split()[0]) for line in lines})
        for cid in present_classes:
            class_frequency[cid] += 1

        valid_samples.append({
            "base_name": base_name,
            "img_path": img_path,
            "txt_path": txt_path,
            "classes": present_classes
        })

    # 2. Estratificação orientada pela classe mais rara de cada imagem
    grouped_by_rarest = defaultdict(list)
    for sample in valid_samples:
        if not sample["classes"]:
            grouped_by_rarest[-1].append(sample)
        else:
            rarest_class = min(sample["classes"], key=lambda cid: class_frequency[cid])
            grouped_by_rarest[rarest_class].append(sample)

    splits = {"train": [], "val": [], "test": []}

    for cid, samples in grouped_by_rarest.items():
        random.shuffle(samples)
        total = len(samples)

        if total >= 3:
            n_val = max(1, round(total * val_ratio))
            n_test = max(1, round(total * test_ratio))
            n_train = total - n_val - n_test
        else:
            n_train = total
            n_val = 0
            n_test = 0

        splits["train"].extend(samples[:n_train])
        splits["val"].extend(samples[n_train:n_train + n_val])
        splits["test"].extend(samples[n_train + n_val:])

    # 3. Criar estrutura de diretórios e copiar arquivos
    for split_name in ["train", "val", "test"]:
        os.makedirs(os.path.join(output_dir, "images", split_name), exist_ok=True)
        os.makedirs(os.path.join(output_dir, "labels", split_name), exist_ok=True)

        for sample in splits[split_name]:
            dest_img = os.path.join(output_dir, "images", split_name, f"{sample['base_name']}.jpg")
            dest_txt = os.path.join(output_dir, "labels", split_name, f"{sample['base_name']}.txt")
            shutil.copy2(sample["img_path"], dest_img)
            shutil.copy2(sample["txt_path"], dest_txt)

    # 4. Adicionar imagens de fundo (soja limpa sem pragas) se fornecidas
    if background_dir and os.path.exists(background_dir):
        bg_files = [
            f for f in sorted(os.listdir(background_dir))
            if f.lower().endswith((".png", ".jpg", ".jpeg"))
        ]
        random.shuffle(bg_files)
        split_idx = int(len(bg_files) * 0.85)
        bg_splits = {"train": bg_files[:split_idx], "val": bg_files[split_idx:]}

        for split_name, files in bg_splits.items():
            for bg_file in files:
                base_bg = os.path.splitext(bg_file)[0]
                src_bg = os.path.join(background_dir, bg_file)
                dest_bg_img = os.path.join(output_dir, "images", split_name, bg_file)
                dest_bg_txt = os.path.join(output_dir, "labels", split_name, f"{base_bg}.txt")

                shutil.copy2(src_bg, dest_bg_img)
                open(dest_bg_txt, "w", encoding="utf-8").close()

    # 5. Gerar o arquivo data.yaml pronto para o Ultralytics YOLO
    yaml_path = os.path.join(output_dir, "data.yaml")
    with open(yaml_path, "w", encoding="utf-8") as f:
        f.write(f"path: {os.path.abspath(output_dir)}\n")
        f.write("train: images/train\n")
        f.write("val: images/val\n")
        f.write("test: images/test\n\n")
        f.write(f"nc: {len(class_names)}\n")
        f.write("names:\n")
        for idx, name in enumerate(class_names):
            f.write(f"  {idx}: {name}\n")

    # 6. Exibir relatório final da divisão
    print("Dataset estruturado com sucesso!")
    for split_name in ["train", "val", "test"]:
        split_counts = Counter()
        for sample in splits[split_name]:
            for cid in sample["classes"]:
                split_counts[class_names[cid]] += 1
        print(f"\n--- SPLIT: {split_name.upper()} (Total imagens: {len(splits[split_name])}) ---")
        for name in class_names:
            print(f"  {name:<32}: {split_counts[name]} imagens")

if __name__ == "__main__":
    base_dir = Path(__file__).resolve().parent

    pasta_origem = base_dir / "INSECT12C-Dataset"
    pasta_destino = base_dir / "dataset_yolo26_pronto"
    
    organize_insect12c_for_yolo(
        source_dir=pasta_origem,
        output_dir=pasta_destino,
    )