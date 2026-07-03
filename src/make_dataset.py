"""生成本地测试图像。"""
from __future__ import annotations

from pathlib import Path
import numpy as np
from PIL import Image, ImageDraw, ImageFilter

DATA_DIR = Path("data")
DATA_DIR.mkdir(exist_ok=True)

SIZE = 256
rng = np.random.default_rng(2026)


def save_gray(arr: np.ndarray, name: str) -> None:
    """保存 8-bit 灰度图。"""
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="L").save(DATA_DIR / name)


def save_rgb(arr: np.ndarray, name: str) -> None:
    """保存 8-bit RGB 图。"""
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    Image.fromarray(arr, mode="RGB").save(DATA_DIR / name)


def gradient_shapes() -> None:
    """生成灰度渐变和几何图形。"""
    x = np.linspace(0, 255, SIZE, dtype=np.float32)
    y = np.linspace(0, 255, SIZE, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)
    arr = 0.55 * xx + 0.45 * yy
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="L")
    draw = ImageDraw.Draw(img)
    draw.rectangle((30, 40, 110, 130), fill=45)
    draw.ellipse((145, 55, 225, 135), fill=220)
    draw.line((20, 220, 235, 170), fill=10, width=5)
    img.save(DATA_DIR / "gradient_shapes.png")


def checker_circle() -> None:
    """生成棋盘格和圆形图。"""
    block = 16
    arr = np.indices((SIZE, SIZE)).sum(axis=0) // block
    arr = (arr % 2) * 180 + 40
    img = Image.fromarray(arr.astype(np.uint8), mode="L")
    draw = ImageDraw.Draw(img)
    draw.ellipse((64, 64, 192, 192), outline=255, width=8)
    draw.rectangle((92, 92, 164, 164), fill=120)
    img.save(DATA_DIR / "checker_circle.png")


def texture_blocks() -> None:
    """生成带局部纹理的灰度图。"""
    base = rng.normal(128, 40, size=(SIZE, SIZE))
    for i in range(0, SIZE, 32):
        for j in range(0, SIZE, 32):
            base[i:i + 32, j:j + 32] += ((i + j) % 96) - 48
    img = Image.fromarray(np.clip(base, 0, 255).astype(np.uint8), mode="L")
    img = img.filter(ImageFilter.GaussianBlur(radius=0.8))
    img.save(DATA_DIR / "texture_blocks.png")


def synthetic_photo_like() -> None:
    """生成接近自然图像分布的灰度图。"""
    x = np.linspace(-1, 1, SIZE)
    y = np.linspace(-1, 1, SIZE)
    xx, yy = np.meshgrid(x, y)
    arr = 130 + 70 * np.sin(3 * xx) * np.cos(4 * yy)
    arr += 50 * np.exp(-((xx + 0.35) ** 2 + (yy - 0.25) ** 2) / 0.08)
    arr -= 45 * np.exp(-((xx - 0.35) ** 2 + (yy + 0.25) ** 2) / 0.05)
    arr += rng.normal(0, 5, size=(SIZE, SIZE))
    save_gray(arr, "synthetic_photo_like.png")


def color_gradient_shapes() -> None:
    """生成彩色渐变和几何图形。"""
    x = np.linspace(0, 255, SIZE, dtype=np.float32)
    y = np.linspace(0, 255, SIZE, dtype=np.float32)
    xx, yy = np.meshgrid(x, y)
    r = xx
    g = yy
    b = 180 + 60 * np.sin(xx / 18) * np.cos(yy / 25)
    arr = np.stack([r, g, b], axis=-1)
    img = Image.fromarray(np.clip(arr, 0, 255).astype(np.uint8), mode="RGB")
    draw = ImageDraw.Draw(img)
    draw.rectangle((35, 45, 115, 135), fill=(220, 40, 60))
    draw.ellipse((145, 60, 225, 140), fill=(40, 220, 120))
    draw.line((20, 220, 235, 170), fill=(20, 20, 230), width=5)
    img.save(DATA_DIR / "color_gradient_shapes.png")


def color_texture() -> None:
    """生成彩色纹理图。"""
    base = rng.normal(0, 18, size=(SIZE, SIZE, 3))
    x = np.linspace(0, 1, SIZE)
    y = np.linspace(0, 1, SIZE)
    xx, yy = np.meshgrid(x, y)
    r = 90 + 120 * xx + base[..., 0]
    g = 80 + 120 * yy + base[..., 1]
    b = 120 + 80 * np.sin(6 * xx) * np.cos(5 * yy) + base[..., 2]
    arr = np.stack([r, g, b], axis=-1)
    save_rgb(arr, "color_texture.png")


if __name__ == "__main__":
    gradient_shapes()
    checker_circle()
    texture_blocks()
    synthetic_photo_like()
    color_gradient_shapes()
    color_texture()
    print(f"数据集已生成：{DATA_DIR.resolve()}")
