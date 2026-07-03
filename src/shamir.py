"""Shamir 图像分图与恢复。"""
from __future__ import annotations

import numpy as np


def mod_inverse(a: int, p: int) -> int:
    """计算模 p 逆元。"""
    return pow(int(a) % p, -1, p)


def generate_shares(image: np.ndarray, t: int = 3, n: int = 5, p: int = 257, seed: int = 2026) -> list[np.ndarray]:
    """为灰度图或 RGB 图生成 n 张份额。"""
    if image.ndim not in (2, 3):
        raise ValueError("仅支持二维灰度图或三维 RGB 图。")
    if not (1 < t <= n):
        raise ValueError("参数必须满足 1 < t <= n。")
    if p <= int(image.max()):
        raise ValueError("有限域大小 p 必须大于图像最大像素值。")

    rng = np.random.default_rng(seed)
    secret = image.astype(np.int64) % p

    # 常数项是原像素，其余系数随机。
    coeffs = [secret]
    for _ in range(1, t):
        coeffs.append(rng.integers(0, p, size=secret.shape, dtype=np.int64))

    shares: list[np.ndarray] = []
    for x in range(1, n + 1):
        y = np.zeros_like(secret, dtype=np.int64)
        x_power = 1
        for c in coeffs:
            y = (y + c * x_power) % p
            x_power = (x_power * x) % p
        shares.append(y.astype(np.uint16))
    return shares


def lagrange_coefficients_at_zero(x_values: list[int], p: int = 257) -> list[int]:
    """计算 x=0 处的拉格朗日系数。"""
    coeffs = []
    for i, xi in enumerate(x_values):
        numerator = 1
        denominator = 1
        for j, xj in enumerate(x_values):
            if i == j:
                continue
            numerator = (numerator * (-xj)) % p
            denominator = (denominator * (xi - xj)) % p
        coeffs.append((numerator * mod_inverse(denominator, p)) % p)
    return coeffs


def recover_image(selected_shares: list[np.ndarray], x_values: list[int], p: int = 257) -> np.ndarray:
    """从选定份额恢复图像。"""
    if len(selected_shares) != len(x_values):
        raise ValueError("份额数量必须与 x 坐标数量一致。")
    if len(selected_shares) < 2:
        raise ValueError("本实验至少需要两张份额才能进行插值演示。")

    coeffs = lagrange_coefficients_at_zero(x_values, p)
    acc = np.zeros_like(selected_shares[0], dtype=np.int64)
    for share, c in zip(selected_shares, coeffs):
        acc = (acc + share.astype(np.int64) * c) % p

    # 正常恢复应在 0..255；保存图像前裁掉异常值 256。
    acc = np.where(acc == 256, 255, acc)
    return np.clip(acc, 0, 255).astype(np.uint8)


def fake_recover_with_insufficient_shares(selected_shares: list[np.ndarray], x_values: list[int], p: int = 257) -> np.ndarray:
    """演示低于门限时的错误恢复。"""
    return recover_image(selected_shares, x_values, p)
