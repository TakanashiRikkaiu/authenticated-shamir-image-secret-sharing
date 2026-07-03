"""实验评价指标。"""
from __future__ import annotations

import math
import numpy as np


def mse(a: np.ndarray, b: np.ndarray) -> float:
    """计算均方误差。"""
    diff = a.astype(np.float64) - b.astype(np.float64)
    return float(np.mean(diff * diff))


def psnr(a: np.ndarray, b: np.ndarray) -> float:
    """计算峰值信噪比。"""
    value = mse(a, b)
    if value == 0:
        return float("inf")
    return 10.0 * math.log10((255.0 ** 2) / value)


def exact_match(a: np.ndarray, b: np.ndarray) -> bool:
    """判断两幅图是否逐像素一致。"""
    return bool(np.array_equal(a, b))


def safe_mean(values: list[float]) -> float:
    """求平均值；空列表返回 0。"""
    if not values:
        return 0.0
    return float(np.mean(values))
