"""绘图和图像保存工具。"""
from __future__ import annotations

import base64
import gc
from pathlib import Path
import textwrap

import matplotlib.pyplot as plt
import numpy as np
from PIL import Image


PAPER_COLORS = {
    "primary": "#269C92",
    "primary_dark": "#176B73",
    "bar_fill": "#9ADBCB",
    "accent": "#7EBCE6",
    "light_grid": "#E4F1EF",
    "axis": "#304A4F",
}


def setup_matplotlib() -> None:
    """设置论文图常用样式。"""
    plt.rcParams.update({
        "font.family": "Times New Roman",
        "font.serif": ["Times New Roman", "DejaVu Serif"],
        "mathtext.fontset": "stix",
        "axes.unicode_minus": False,
        "axes.edgecolor": PAPER_COLORS["axis"],
        "axes.linewidth": 0.8,
        "axes.labelsize": 11,
        "axes.titlesize": 12,
        "axes.titleweight": "normal",
        "xtick.labelsize": 10,
        "ytick.labelsize": 10,
        "xtick.color": PAPER_COLORS["axis"],
        "ytick.color": PAPER_COLORS["axis"],
        "xtick.direction": "in",
        "ytick.direction": "in",
        "xtick.major.size": 3.5,
        "ytick.major.size": 3.5,
        "legend.frameon": False,
        "figure.facecolor": "white",
        "axes.facecolor": "white",
        "savefig.facecolor": "white",
        "savefig.edgecolor": "white",
        "svg.fonttype": "none",
        "pdf.fonttype": 42,
        "ps.fonttype": 42,
    })


def polish_axes(ax: plt.Axes) -> None:
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.spines["left"].set_linewidth(0.8)
    ax.spines["bottom"].set_linewidth(0.8)
    ax.grid(True, axis="y", color=PAPER_COLORS["light_grid"], linewidth=0.6, linestyle="-", alpha=0.85)
    ax.set_axisbelow(True)


def save_raster_svg(png_path: Path) -> None:
    """把 PNG 包装成 SVG。"""
    with Image.open(png_path) as img:
        width, height = img.size
    encoded = base64.b64encode(png_path.read_bytes()).decode("ascii")
    svg = (
        f'<svg xmlns="http://www.w3.org/2000/svg" width="{width}" height="{height}" '
        f'viewBox="0 0 {width} {height}">'
        f'<image width="{width}" height="{height}" href="data:image/png;base64,{encoded}"/>'
        "</svg>\n"
    )
    png_path.with_suffix(".svg").write_text(svg, encoding="utf-8")


def save_figure(
    fig: plt.Figure,
    out_path: str | Path,
    dpi: int = 600,
    pad_inches: float = 0.08,
    vector_svg: bool = True,
) -> None:
    """同时保存 PNG 和 SVG。"""
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig.savefig(out_path, dpi=dpi, bbox_inches="tight", pad_inches=pad_inches)
    if vector_svg:
        fig.savefig(out_path.with_suffix(".svg"), format="svg", bbox_inches="tight", pad_inches=pad_inches)
    else:
        save_raster_svg(out_path)


def save_image(arr: np.ndarray, path: str | Path) -> None:
    """保存灰度图或 RGB 图。"""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    arr = np.clip(arr, 0, 255).astype(np.uint8)
    if arr.ndim == 2:
        Image.fromarray(arr, mode="L").save(path)
    elif arr.ndim == 3:
        Image.fromarray(arr, mode="RGB").save(path)
    else:
        raise ValueError("只能保存二维灰度图或三维 RGB 图。")


def save_share_preview(share: np.ndarray, path: str | Path) -> None:
    """保存份额预览图。"""
    preview = (share % 256).astype(np.uint8)
    save_image(preview, path)


def abs_difference(a: np.ndarray, b: np.ndarray) -> np.ndarray:
    """生成差分图。"""
    diff = np.abs(a.astype(np.int16) - b.astype(np.int16)).astype(np.uint8)
    return diff


def save_grid(images: list[np.ndarray], titles: list[str], out_path: str | Path, cols: int | None = None, figsize_unit: float = 3.2) -> None:
    """保存图像网格。"""
    setup_matplotlib()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    n = len(images)
    if cols is None:
        cols = n
    rows = int(np.ceil(n / cols))
    fig_w = figsize_unit * cols
    fig_h = figsize_unit * rows + 0.45 * rows
    fig = plt.figure(figsize=(fig_w, fig_h))
    for idx, (img, title) in enumerate(zip(images, titles), start=1):
        ax = fig.add_subplot(rows, cols, idx)
        if img.ndim == 2:
            ax.imshow(img, cmap="gray", vmin=0, vmax=255)
        else:
            ax.imshow(img)
        ax.set_title(textwrap.fill(title, width=22), fontsize=12, pad=8)
        ax.axis("off")
    fig.tight_layout(pad=1.0)
    save_figure(fig, out_path, dpi=600, pad_inches=0.12, vector_svg=False)
    plt.close(fig)
    gc.collect()


def save_line_chart(x_values: list, y_values: list[float], xlabel: str, ylabel: str, title: str, out_path: str | Path) -> None:
    """保存折线图。"""
    setup_matplotlib()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5.2, 3.4))
    ax.plot(
        x_values,
        y_values,
        color=PAPER_COLORS["primary"],
        linewidth=1.8,
        marker="o",
        markersize=4.8,
        markerfacecolor="white",
        markeredgecolor=PAPER_COLORS["primary_dark"],
        markeredgewidth=1.2,
    )
    ax.set_xlabel(xlabel, labelpad=7)
    ax.set_ylabel(ylabel, labelpad=7)
    ax.set_title(title, pad=10)
    polish_axes(ax)
    fig.tight_layout(pad=0.9)
    save_figure(fig, out_path, dpi=600, pad_inches=0.08)
    plt.close(fig)
    gc.collect()


def save_bar_chart(labels: list[str], values: list[float], xlabel: str, ylabel: str, title: str, out_path: str | Path) -> None:
    """保存柱状图。"""
    setup_matplotlib()
    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(5.6, 3.5))
    ax.bar(
        labels,
        values,
        color=PAPER_COLORS["bar_fill"],
        edgecolor=PAPER_COLORS["primary_dark"],
        linewidth=0.65,
        alpha=0.96,
        width=0.64,
    )
    ax.set_xlabel(xlabel, labelpad=7)
    ax.set_ylabel(ylabel, labelpad=7)
    ax.set_title(title, pad=10)
    ax.tick_params(axis="x", rotation=18)
    for label in ax.get_xticklabels():
        label.set_horizontalalignment("right")
    polish_axes(ax)
    fig.tight_layout(pad=0.9)
    save_figure(fig, out_path, dpi=600, pad_inches=0.08)
    plt.close(fig)
    gc.collect()
