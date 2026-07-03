"""模拟份额块篡改。"""
from __future__ import annotations

import numpy as np

from auth import iter_blocks


def tamper_blocks(
    shares: list[np.ndarray],
    share_ids: list[int],
    block_ids: list[int],
    block_size: int = 16,
    seed: int = 2026,
) -> tuple[list[np.ndarray], np.ndarray]:
    """用随机值替换指定块。"""
    rng = np.random.default_rng(seed)
    tampered = [s.copy() for s in shares]
    block_count = sum(1 for _ in iter_blocks(shares[0].shape, block_size))
    true_map = np.zeros((len(shares), block_count), dtype=bool)
    block_set = set(block_ids)

    for share_id in share_ids:
        share = tampered[share_id - 1]
        for block_id, r0, r1, c0, c1 in iter_blocks(share.shape, block_size):
            if block_id not in block_set:
                continue
            block_shape = share[r0:r1, c0:c1, ...].shape if share.ndim == 3 else share[r0:r1, c0:c1].shape
            noise = rng.integers(0, 257, size=block_shape, dtype=np.uint16)
            if share.ndim == 3:
                share[r0:r1, c0:c1, :] = noise
            else:
                share[r0:r1, c0:c1] = noise
            true_map[share_id - 1, block_id] = True
    return tampered, true_map


def center_block_ids(image_shape: tuple[int, ...], block_size: int = 16, radius_blocks: int = 2) -> list[int]:
    """选取图像中心附近的块。"""
    h, w = image_shape[:2]
    rows = (h + block_size - 1) // block_size
    cols = (w + block_size - 1) // block_size
    cr, cc = rows // 2, cols // 2
    ids = []
    for br in range(max(0, cr - radius_blocks), min(rows, cr + radius_blocks + 1)):
        for bc in range(max(0, cc - radius_blocks), min(cols, cc + radius_blocks + 1)):
            ids.append(br * cols + bc)
    return ids


def random_tamper_case(
    shares: list[np.ndarray],
    share_count_to_tamper: int,
    block_ratio: float,
    block_size: int,
    seed: int,
) -> tuple[list[np.ndarray], np.ndarray]:
    """随机生成一组篡改样例。"""
    rng = np.random.default_rng(seed)
    block_count = sum(1 for _ in iter_blocks(shares[0].shape, block_size))
    tamper_block_count = max(1, int(round(block_count * block_ratio))) if block_ratio > 0 else 0
    share_ids = list(rng.choice(np.arange(1, len(shares) + 1), size=share_count_to_tamper, replace=False))
    block_ids = list(rng.choice(np.arange(block_count), size=tamper_block_count, replace=False)) if tamper_block_count > 0 else []
    return tamper_blocks(shares, share_ids, block_ids, block_size=block_size, seed=seed + 1)
