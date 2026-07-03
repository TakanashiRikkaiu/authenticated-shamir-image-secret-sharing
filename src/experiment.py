"""运行 Shamir 图像秘密共享实验。"""
from __future__ import annotations

import argparse
import itertools
import json
import shutil
import time
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

from auth import (
    authenticated_recover,
    block_vector_to_image,
    combined_tamper_map,
    generate_auth_manifest,
    save_manifest,
    verify_shares,
)
from metrics import exact_match, mse, psnr, safe_mean
from plot_utils import abs_difference, save_bar_chart, save_grid, save_image, save_line_chart, save_share_preview
from shamir import fake_recover_with_insufficient_shares, generate_shares, recover_image
from tamper import center_block_ids, random_tamper_case, tamper_blocks

P = 257
GRAY_IMAGES = [
    "gradient_shapes.png",
    "checker_circle.png",
    "texture_blocks.png",
    "synthetic_photo_like.png",
]
COLOR_IMAGES = [
    "color_gradient_shapes.png",
    "color_texture.png",
]


def image_stem(path: str | Path) -> str:
    """返回不含扩展名的图像名。"""
    return Path(path).stem


def load_image(path: str | Path, size: int = 256, color: bool = False) -> np.ndarray:
    """读取并缩放图像。"""
    mode = "RGB" if color else "L"
    img = Image.open(path).convert(mode).resize((size, size))
    return np.array(img, dtype=np.uint8)


def write_json(data: Any, path: str | Path) -> None:
    """写入 JSON 数据。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=2)


def normalize_for_json(obj: Any) -> Any:
    """把 numpy 类型转成 JSON 可写类型。"""
    if isinstance(obj, dict):
        return {k: normalize_for_json(v) for k, v in obj.items()}
    if isinstance(obj, list):
        return [normalize_for_json(x) for x in obj]
    if isinstance(obj, tuple):
        return [normalize_for_json(x) for x in obj]
    if isinstance(obj, np.generic):
        return obj.item()
    if isinstance(obj, float) and np.isinf(obj):
        return "Infinity"
    return obj


def prepare_output_dirs(root: Path, name: str, clean: bool = True) -> tuple[Path, Path, Path]:
    """准备单张图像的输出目录。"""
    image_dir = root / name
    if clean and image_dir.exists():
        shutil.rmtree(image_dir)
    shares_dir = image_dir / "shares"
    results_dir = image_dir / "results"
    auth_dir = image_dir / "auth"
    shares_dir.mkdir(parents=True, exist_ok=True)
    results_dir.mkdir(parents=True, exist_ok=True)
    auth_dir.mkdir(parents=True, exist_ok=True)
    return shares_dir, results_dir, auth_dir


def save_shares(shares: list[np.ndarray], shares_dir: Path) -> None:
    """保存份额数组和预览图。"""
    for i, share in enumerate(shares, start=1):
        np.save(shares_dir / f"share_{i}.npy", share)
        save_share_preview(share, shares_dir / f"share_{i}_preview.png")


def basic_experiment(image: np.ndarray, image_path: Path, output_root: Path, t: int, n: int, seed: int, color: bool) -> dict[str, Any]:
    """测试门限恢复和低于门限失败。"""
    name = image_stem(image_path)
    shares_dir, results_dir, _ = prepare_output_dirs(output_root, name, clean=True)

    save_image(image, results_dir / "original.png")

    start = time.perf_counter()
    shares = generate_shares(image, t=t, n=n, p=P, seed=seed)
    share_time = time.perf_counter() - start
    save_shares(shares, shares_dir)

    selected_indices = list(range(1, t + 1))
    selected_shares = [shares[i - 1] for i in selected_indices]
    start = time.perf_counter()
    recovered = recover_image(selected_shares, selected_indices, p=P)
    recovery_time = time.perf_counter() - start

    diff_success = abs_difference(image, recovered)
    save_image(recovered, results_dir / "recovered_t_shares.png")
    save_image(diff_success, results_dir / "difference_t_shares.png")
    save_grid(
        [image, recovered, diff_success],
        ["Original Image", f"Recovered with {t} Shares", "Difference Map"],
        results_dir / "fig01_basic_recovery_success.png",
        cols=3,
    )

    k = max(2, t - 1)
    low_indices = list(range(1, k + 1))
    low_shares = [shares[i - 1] for i in low_indices]
    wrong = fake_recover_with_insufficient_shares(low_shares, low_indices, p=P)
    diff_fail = abs_difference(image, wrong)
    save_image(wrong, results_dir / f"wrong_recovery_{k}_shares.png")
    save_image(diff_fail, results_dir / f"difference_{k}_shares.png")
    save_grid(
        [image, wrong, diff_fail],
        ["Original Image", f"Attempt with {k} Shares", "Difference Map"],
        results_dir / "fig02_threshold_failure.png",
        cols=3,
    )

    # 合成份额预览图。
    preview_images = [(s % 256).astype(np.uint8) for s in shares]
    save_grid(
        preview_images,
        [f"Share {i}" for i in range(1, n + 1)],
        results_dir / "fig03_share_previews.png",
        cols=min(n, 5),
    )

    combination_rows = []
    for combo in itertools.combinations(range(1, n + 1), t):
        selected = [shares[i - 1] for i in combo]
        rec = recover_image(selected, list(combo), p=P)
        combination_rows.append({
            "combo": list(combo),
            "mse": mse(image, rec),
            "psnr": psnr(image, rec),
            "exact_match": exact_match(image, rec),
        })

    metrics = {
        "image": str(image_path),
        "color": color,
        "size": list(image.shape),
        "t": t,
        "n": n,
        "p": P,
        "share_generation_time_sec": share_time,
        "recovery_time_sec": recovery_time,
        "success_recovery": {
            "selected_indices": selected_indices,
            "mse": mse(image, recovered),
            "psnr": psnr(image, recovered),
            "exact_match": exact_match(image, recovered),
        },
        "below_threshold_failure": {
            "selected_indices": low_indices,
            "mse": mse(image, wrong),
            "psnr": psnr(image, wrong),
            "exact_match": exact_match(image, wrong),
        },
        "combination_test": combination_rows,
    }
    write_json(normalize_for_json(metrics), output_root / name / "metrics_basic.json")
    return metrics


def tamper_recovery_case(
    image: np.ndarray,
    image_path: Path,
    output_root: Path,
    t: int,
    n: int,
    block_size: int,
    seed: int,
    tamper_share_ids: list[int],
    case_name: str,
    color: bool,
) -> dict[str, Any]:
    """运行一次固定区域篡改恢复实验。"""
    name = image_stem(image_path)
    image_dir = output_root / name
    shares_dir = image_dir / "shares"
    results_dir = image_dir / "results" / case_name
    auth_dir = image_dir / "auth"
    results_dir.mkdir(parents=True, exist_ok=True)
    auth_dir.mkdir(parents=True, exist_ok=True)

    shares = generate_shares(image, t=t, n=n, p=P, seed=seed)
    if not shares_dir.exists():
        shares_dir.mkdir(parents=True, exist_ok=True)
        save_shares(shares, shares_dir)

    manifest = generate_auth_manifest(shares, block_size=block_size)
    save_manifest(manifest, auth_dir / "auth_manifest.json")

    block_ids = center_block_ids(image.shape, block_size=block_size, radius_blocks=2)
    tampered_shares, true_tamper_map = tamper_blocks(
        shares,
        share_ids=tamper_share_ids,
        block_ids=block_ids,
        block_size=block_size,
        seed=seed + 99,
    )

    valid_mask, detected_tamper_map = verify_shares(tampered_shares, manifest)
    recovered_auth, unrecoverable_map = authenticated_recover(
        tampered_shares,
        valid_mask,
        t=t,
        p=P,
        block_size=block_size,
        fill_value=0,
    )

    # Baseline 不做认证，直接取前 t 张份额恢复。
    baseline_indices = list(range(1, t + 1))
    baseline_recovered = recover_image([tampered_shares[i - 1] for i in baseline_indices], baseline_indices, p=P)

    detect_map_img = combined_tamper_map(detected_tamper_map, image.shape, block_size)
    true_map_img = combined_tamper_map(true_tamper_map, image.shape, block_size)
    diff_auth = abs_difference(image, recovered_auth)
    diff_baseline = abs_difference(image, baseline_recovered)

    save_image(true_map_img, results_dir / "true_tamper_map.png")
    save_image(detect_map_img, results_dir / "detected_tamper_map.png")
    save_image(unrecoverable_map, results_dir / "unrecoverable_map.png")
    save_image(recovered_auth, results_dir / "authenticated_recovered.png")
    save_image(baseline_recovered, results_dir / "baseline_recovered.png")
    save_image(diff_auth, results_dir / "authenticated_difference.png")
    save_image(diff_baseline, results_dir / "baseline_difference.png")

    tampered_preview = (tampered_shares[tamper_share_ids[0] - 1] % 256).astype(np.uint8)
    save_image(tampered_preview, results_dir / f"tampered_share_{tamper_share_ids[0]}_preview.png")

    save_grid(
        [image, tampered_preview, true_map_img, detect_map_img, recovered_auth, unrecoverable_map],
        [
            "Original Image",
            f"Tampered Share {tamper_share_ids[0]}",
            "True Tamper Map",
            "Detected Tamper Map",
            "Authenticated Recovery",
            "Unrecoverable Area",
        ],
        results_dir / "fig04_tamper_detection_and_recovery.png",
        cols=3,
    )

    save_grid(
        [image, baseline_recovered, diff_baseline, recovered_auth, diff_auth, unrecoverable_map],
        [
            "Original Image",
            "Baseline Recovery without Authentication",
            "Baseline Difference Map",
            "Authenticated Recovery",
            "Authenticated Difference Map",
            "Unrecoverable Area",
        ],
        results_dir / "fig05_baseline_vs_authenticated.png",
        cols=3,
    )

    tp = int(np.logical_and(true_tamper_map, detected_tamper_map).sum())
    fp = int(np.logical_and(~true_tamper_map, detected_tamper_map).sum())
    fn = int(np.logical_and(true_tamper_map, ~detected_tamper_map).sum())
    tn = int(np.logical_and(~true_tamper_map, ~detected_tamper_map).sum())
    precision = tp / (tp + fp) if (tp + fp) else 1.0
    recall = tp / (tp + fn) if (tp + fn) else 1.0
    detection_accuracy = (tp + tn) / (tp + fp + fn + tn)
    recovered_block_rate = 1.0 - float((unrecoverable_map > 0).mean())

    metrics = {
        "case_name": case_name,
        "tamper_share_ids": tamper_share_ids,
        "tampered_block_count_per_share": len(block_ids),
        "block_size": block_size,
        "detection": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "tn": tn,
            "precision": precision,
            "recall": recall,
            "accuracy": detection_accuracy,
        },
        "authenticated_recovery": {
            "mse": mse(image, recovered_auth),
            "psnr": psnr(image, recovered_auth),
            "exact_match": exact_match(image, recovered_auth),
            "recoverable_pixel_rate": recovered_block_rate,
        },
        "baseline_recovery": {
            "mse": mse(image, baseline_recovered),
            "psnr": psnr(image, baseline_recovered),
            "exact_match": exact_match(image, baseline_recovered),
        },
    }
    write_json(normalize_for_json(metrics), results_dir / "metrics_tamper_case.json")
    return metrics


def ratio_experiment(
    image: np.ndarray,
    image_path: Path,
    output_root: Path,
    t: int,
    n: int,
    block_size: int,
    repeats: int,
    seed: int,
) -> list[dict[str, Any]]:
    """测试不同篡改比例下的恢复效果。"""
    name = image_stem(image_path)
    results_dir = output_root / name / "results" / "ratio_experiment"
    results_dir.mkdir(parents=True, exist_ok=True)
    shares = generate_shares(image, t=t, n=n, p=P, seed=seed)
    manifest = generate_auth_manifest(shares, block_size=block_size)

    ratios = [0.0, 0.05, 0.10, 0.20, 0.30, 0.40]
    rows = []
    for ratio in ratios:
        mse_values = []
        psnr_values = []
        recovery_rates = []
        runtimes = []
        exact_values = []
        for r in range(repeats):
            tampered_shares, true_map = random_tamper_case(
                shares,
                share_count_to_tamper=min(n, n - t + 1),
                block_ratio=ratio,
                block_size=block_size,
                seed=seed + 1000 + r + int(ratio * 1000),
            )
            start = time.perf_counter()
            valid_mask, detected_map = verify_shares(tampered_shares, manifest)
            recovered, unrecoverable = authenticated_recover(tampered_shares, valid_mask, t=t, p=P, block_size=block_size)
            runtimes.append(time.perf_counter() - start)
            mse_values.append(mse(image, recovered))
            ps = psnr(image, recovered)
            psnr_values.append(99.0 if np.isinf(ps) else ps)
            recovery_rates.append(1.0 - float((unrecoverable > 0).mean()))
            exact_values.append(1.0 if exact_match(image, recovered) else 0.0)
        rows.append({
            "tamper_ratio": ratio,
            "repeat": repeats,
            "avg_mse": safe_mean(mse_values),
            "avg_psnr_capped_99": safe_mean(psnr_values),
            "avg_recovery_rate": safe_mean(recovery_rates),
            "exact_match_rate": safe_mean(exact_values),
            "avg_runtime_sec": safe_mean(runtimes),
        })

    write_json(normalize_for_json(rows), results_dir / "metrics_ratio_experiment.json")
    save_line_chart(
        [str(int(x["tamper_ratio"] * 100)) + "%" for x in rows],
        [x["avg_recovery_rate"] * 100 for x in rows],
        "Tamper Ratio",
        "Recovery Success Rate (%)",
        "Recovery Rate under Different Tamper Ratios",
        results_dir / "fig06_recovery_rate_vs_tamper_ratio.png",
    )
    save_line_chart(
        [str(int(x["tamper_ratio"] * 100)) + "%" for x in rows],
        [x["avg_psnr_capped_99"] for x in rows],
        "Tamper Ratio",
        "PSNR (dB, Infinity Capped at 99)",
        "PSNR under Different Tamper Ratios",
        results_dir / "fig07_psnr_vs_tamper_ratio.png",
    )
    save_bar_chart(
        [str(int(x["tamper_ratio"] * 100)) + "%" for x in rows],
        [x["avg_runtime_sec"] for x in rows],
        "Tamper Ratio",
        "Runtime (s)",
        "Runtime under Different Tamper Ratios",
        results_dir / "fig08_runtime_vs_tamper_ratio.png",
    )
    return rows


def parameter_experiment(
    image: np.ndarray,
    image_path: Path,
    output_root: Path,
    block_size: int,
    seed: int,
) -> list[dict[str, Any]]:
    """测试不同门限参数下的耗时。"""
    name = image_stem(image_path)
    results_dir = output_root / name / "results" / "parameter_experiment"
    results_dir.mkdir(parents=True, exist_ok=True)
    params = [(2, 3), (3, 5), (4, 6), (5, 8)]
    rows = []
    for t, n in params:
        start = time.perf_counter()
        shares = generate_shares(image, t=t, n=n, p=P, seed=seed + t * 10 + n)
        gen_time = time.perf_counter() - start
        selected_indices = list(range(1, t + 1))
        start = time.perf_counter()
        recovered = recover_image([shares[i - 1] for i in selected_indices], selected_indices, p=P)
        rec_time = time.perf_counter() - start
        rows.append({
            "t": t,
            "n": n,
            "parameter": f"({t},{n})",
            "tolerable_lost_or_tampered_shares": n - t,
            "share_generation_time_sec": gen_time,
            "recovery_time_sec": rec_time,
            "mse": mse(image, recovered),
            "psnr": psnr(image, recovered),
            "exact_match": exact_match(image, recovered),
        })
    write_json(normalize_for_json(rows), results_dir / "metrics_parameter_experiment.json")
    save_bar_chart(
        [x["parameter"] for x in rows],
        [x["share_generation_time_sec"] for x in rows],
        "Parameter (t,n)",
        "Share Generation Time (s)",
        "Generation Time for Different Parameters",
        results_dir / "fig09_generation_time_different_parameters.png",
    )
    save_bar_chart(
        [x["parameter"] for x in rows],
        [x["recovery_time_sec"] for x in rows],
        "Parameter (t,n)",
        "Recovery Time (s)",
        "Recovery Time for Different Parameters",
        results_dir / "fig10_recovery_time_different_parameters.png",
    )
    return rows


def run_one_image(image_path: Path, output_root: Path, t: int, n: int, size: int, block_size: int, repeats: int, seed: int, color: bool) -> dict[str, Any]:
    """对单张图像运行完整实验。"""
    image = load_image(image_path, size=size, color=color)
    basic = basic_experiment(image, image_path, output_root, t=t, n=n, seed=seed, color=color)
    case_a = tamper_recovery_case(
        image,
        image_path,
        output_root,
        t=t,
        n=n,
        block_size=block_size,
        seed=seed,
        tamper_share_ids=list(range(1, n - t + 1)),
        case_name="case_A_recoverable_two_tampered_shares",
        color=color,
    )
    case_b = tamper_recovery_case(
        image,
        image_path,
        output_root,
        t=t,
        n=n,
        block_size=block_size,
        seed=seed,
        tamper_share_ids=list(range(1, n - t + 2)),
        case_name="case_B_unrecoverable_three_tampered_shares",
        color=color,
    )
    ratios = ratio_experiment(image, image_path, output_root, t=t, n=n, block_size=block_size, repeats=repeats, seed=seed)
    params = parameter_experiment(image, image_path, output_root, block_size=block_size, seed=seed)
    return {
        "image": str(image_path),
        "basic": basic,
        "case_A": case_a,
        "case_B": case_b,
        "ratio_experiment": ratios,
        "parameter_experiment": params,
    }


def build_summary_figures(output_root: Path, image_names: list[str]) -> None:
    """生成跨图像总览图。"""
    success_imgs, success_titles = [], []
    tamper_imgs, tamper_titles = [], []
    for name in image_names:
        base = output_root / name / "results"
        original = np.array(Image.open(base / "original.png").convert("RGB"))
        recovered = np.array(Image.open(base / "recovered_t_shares.png").convert("RGB"))
        wrong = np.array(Image.open(base / "wrong_recovery_2_shares.png").convert("RGB"))
        diff = np.array(Image.open(base / "difference_2_shares.png").convert("RGB"))
        success_imgs.extend([original, recovered, wrong, diff])
        success_titles.extend([
            f"{name}: Original",
            "Success: t Shares",
            "Failure: Below Threshold",
            "Failure Difference",
        ])

        case_a = base / "case_A_recoverable_two_tampered_shares"
        case_b = base / "case_B_unrecoverable_three_tampered_shares"
        det = np.array(Image.open(case_a / "detected_tamper_map.png").convert("RGB"))
        auth = np.array(Image.open(case_a / "authenticated_recovered.png").convert("RGB"))
        unrecover = np.array(Image.open(case_b / "unrecoverable_map.png").convert("RGB"))
        auth_b = np.array(Image.open(case_b / "authenticated_recovered.png").convert("RGB"))
        tamper_imgs.extend([original, det, auth, unrecover, auth_b])
        tamper_titles.extend([
            f"{name}: Original",
            "Detected Tamper Map",
            "Recoverable Case Result",
            "Unrecoverable Map",
            "Unrecoverable Case Result",
        ])
    save_grid(success_imgs, success_titles, output_root / "summary_all_images_success_failure.png", cols=4, figsize_unit=2.4)
    save_grid(tamper_imgs, tamper_titles, output_root / "summary_all_images_tamper_recovery.png", cols=5, figsize_unit=2.25)


def main() -> None:
    parser = argparse.ArgumentParser(description="认证式 Shamir 图像秘密共享完整实验")
    parser.add_argument("--mode", choices=["gray", "color", "all"], default="all", help="运行灰度、彩色或全部实验")
    parser.add_argument("--t", type=int, default=3, help="门限 t")
    parser.add_argument("--n", type=int, default=5, help="份额总数 n")
    parser.add_argument("--size", type=int, default=256, help="图像尺寸")
    parser.add_argument("--block-size", type=int, default=16, help="块级认证大小")
    parser.add_argument("--repeats", type=int, default=5, help="随机实验重复次数")
    parser.add_argument("--seed", type=int, default=2026, help="随机种子")
    parser.add_argument("--output", type=str, default="outputs", help="输出目录")
    args = parser.parse_args()

    output_root = Path(args.output)
    output_root.mkdir(exist_ok=True)

    image_jobs: list[tuple[str, bool]] = []
    if args.mode in ("gray", "all"):
        image_jobs.extend((name, False) for name in GRAY_IMAGES)
    if args.mode in ("color", "all"):
        image_jobs.extend((name, True) for name in COLOR_IMAGES)

    all_metrics = []
    completed_names = []
    for idx, (filename, color) in enumerate(image_jobs):
        image_path = Path("data") / filename
        if not image_path.exists():
            raise FileNotFoundError(f"找不到图像 {image_path}，请先运行 python make_dataset.py")
        print(f"[RUN] {filename}")
        metrics = run_one_image(
            image_path,
            output_root=output_root,
            t=args.t,
            n=args.n,
            size=args.size,
            block_size=args.block_size,
            repeats=args.repeats,
            seed=args.seed + idx * 100,
            color=color,
        )
        all_metrics.append(metrics)
        completed_names.append(image_stem(filename))

    write_json(normalize_for_json(all_metrics), output_root / "metrics_all_experiments.json")
    build_summary_figures(output_root, completed_names)
    print(f"[OK] 全部实验完成，结果目录：{output_root.resolve()}")


if __name__ == "__main__":
    main()
