"""份额块认证与局部恢复。"""
from __future__ import annotations

import hashlib
import json
from pathlib import Path
from typing import Any

import numpy as np

from shamir import recover_image


def iter_blocks(shape: tuple[int, ...], block_size: int):
    """按块遍历图像区域。"""
    h, w = shape[:2]
    block_id = 0
    for r0 in range(0, h, block_size):
        r1 = min(r0 + block_size, h)
        for c0 in range(0, w, block_size):
            c1 = min(c0 + block_size, w)
            yield block_id, r0, r1, c0, c1
            block_id += 1


def block_hash(share_id: int, block_id: int, block: np.ndarray, salt: str) -> str:
    """计算单个份额块的哈希。"""
    h = hashlib.sha256()
    h.update(str(share_id).encode("utf-8"))
    h.update(b"|")
    h.update(str(block_id).encode("utf-8"))
    h.update(b"|")
    h.update(salt.encode("utf-8"))
    h.update(b"|")
    h.update(np.ascontiguousarray(block).tobytes())
    return h.hexdigest()


def generate_auth_manifest(shares: list[np.ndarray], block_size: int = 16, salt: str = "xjtu-2026-shamir") -> dict[str, Any]:
    """生成份额块认证清单。"""
    manifest: dict[str, Any] = {
        "block_size": block_size,
        "salt": salt,
        "num_shares": len(shares),
        "shape": list(shares[0].shape),
        "tags": {},
    }
    for share_id, share in enumerate(shares, start=1):
        share_tags = {}
        for block_id, r0, r1, c0, c1 in iter_blocks(share.shape, block_size):
            block = share[r0:r1, c0:c1, ...] if share.ndim == 3 else share[r0:r1, c0:c1]
            share_tags[str(block_id)] = block_hash(share_id, block_id, block, salt)
        manifest["tags"][str(share_id)] = share_tags
    return manifest


def save_manifest(manifest: dict[str, Any], path: str | Path) -> None:
    """保存认证清单。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        json.dump(manifest, f, ensure_ascii=False, indent=2)


def load_manifest(path: str | Path) -> dict[str, Any]:
    """读取认证清单。"""
    with open(path, "r", encoding="utf-8") as f:
        return json.load(f)


def verify_shares(shares: list[np.ndarray], manifest: dict[str, Any]) -> tuple[np.ndarray, np.ndarray]:
    """校验份额块是否被篡改。"""
    block_size = int(manifest["block_size"])
    salt = str(manifest["salt"])
    block_count = sum(1 for _ in iter_blocks(shares[0].shape, block_size))
    valid_mask = np.ones((len(shares), block_count), dtype=bool)

    for share_id, share in enumerate(shares, start=1):
        expected_tags = manifest["tags"][str(share_id)]
        for block_id, r0, r1, c0, c1 in iter_blocks(share.shape, block_size):
            block = share[r0:r1, c0:c1, ...] if share.ndim == 3 else share[r0:r1, c0:c1]
            current = block_hash(share_id, block_id, block, salt)
            valid_mask[share_id - 1, block_id] = (current == expected_tags[str(block_id)])
    return valid_mask, ~valid_mask


def block_vector_to_image(mask: np.ndarray, image_shape: tuple[int, ...], block_size: int) -> np.ndarray:
    """把块级掩码展开成图像大小。"""
    h, w = image_shape[:2]
    out = np.zeros((h, w), dtype=np.uint8)
    for block_id, r0, r1, c0, c1 in iter_blocks(image_shape, block_size):
        if bool(mask[block_id]):
            out[r0:r1, c0:c1] = 255
    return out


def combined_tamper_map(tamper_map: np.ndarray, image_shape: tuple[int, ...], block_size: int) -> np.ndarray:
    """合并多张份额的篡改位置。"""
    return block_vector_to_image(np.any(tamper_map, axis=0), image_shape, block_size)


def authenticated_recover(
    shares: list[np.ndarray],
    valid_mask: np.ndarray,
    t: int,
    p: int = 257,
    block_size: int = 16,
    fill_value: int = 0,
) -> tuple[np.ndarray, np.ndarray]:
    """只使用认证通过的块做恢复。"""
    shape = shares[0].shape
    recovered = np.full(shape, fill_value, dtype=np.uint8)
    unrecoverable = np.zeros(shape[:2], dtype=np.uint8)

    for block_id, r0, r1, c0, c1 in iter_blocks(shape, block_size):
        legal_share_indices = [idx + 1 for idx in range(len(shares)) if valid_mask[idx, block_id]]
        if len(legal_share_indices) >= t:
            selected_x = legal_share_indices[:t]
            selected_blocks = []
            for x in selected_x:
                share = shares[x - 1]
                block = share[r0:r1, c0:c1, ...] if share.ndim == 3 else share[r0:r1, c0:c1]
                selected_blocks.append(block)
            recovered_block = recover_image(selected_blocks, selected_x, p=p)
            if recovered.ndim == 3:
                recovered[r0:r1, c0:c1, :] = recovered_block
            else:
                recovered[r0:r1, c0:c1] = recovered_block
        else:
            unrecoverable[r0:r1, c0:c1] = 255
    return recovered, unrecoverable
