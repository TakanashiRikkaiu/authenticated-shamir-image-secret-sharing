# Authenticated Shamir Image Secret Sharing

<p align="center">
  <b>基于 Shamir 门限秘密共享的认证式图像秘密共享与局部篡改自恢复实验</b>
</p>

<p align="center">
  <img src="assets/frame.png" width="900">
</p>

<p align="center">
  <sub>图 1 认证式图像秘密共享与局部篡改自恢复方案总体架构</sub>
</p>

## 1. 项目简介

本项目对应课程报告《基于 Shamir 门限秘密共享的认证式图像秘密共享与局部篡改自恢复方案分析》。

项目实现了一种基于 **Shamir 门限秘密共享** 的认证式图像秘密共享方案。该方案将原始图像拆分为多张份额图像，使得任意不少于门限数量 `t` 的合法份额可以恢复原图，而少于 `t` 张份额无法获得有效图像内容。

在传统 Shamir 图像秘密共享的基础上，本项目进一步引入 **块级 SHA-256 认证机制**。恢复阶段会先检测每个份额块是否被篡改，再剔除认证失败的非法份额块，并使用剩余合法份额对可恢复区域进行局部恢复。当某一区域合法份额数量不足时，该区域会被标记为不可恢复，而不是盲目生成错误图像。

本项目支持：

- 灰度图像秘密共享与恢复；
- RGB 彩色图像秘密共享与恢复；
- 少于门限份额时的失败恢复实验；
- 块级篡改检测与定位；
- 可恢复篡改场景和不可恢复篡改场景；
- 普通 Shamir 恢复与认证式恢复对比；
- 不同篡改比例实验；
- 不同门限参数实验；
- MSE、PSNR、exact_match、Precision、Recall、Accuracy 等指标统计。

---

## 2. 核心思想

### 2.1 Shamir 门限秘密共享

Shamir 门限秘密共享的基本思想是：将一个秘密值拆分为 `n` 个份额，只有不少于 `t` 个份额合作才能恢复秘密，少于 `t` 个份额无法唯一确定秘密。

对于 8 位图像，一个像素值可以看作一个秘密值 `s`，其取值范围为：

$$
0 \leq s \leq 255
$$

为了在有限域中进行多项式运算，本文选取大于 255 的素数：

$$
p = 257
$$

因此，所有像素值都可以自然映射到有限域：

$$
\mathbb{F}_{257}
$$

对于秘密像素值 `s`，在有限域上随机选取 `t-1` 个系数，构造 `t-1` 次多项式：

$$
f(x)=s+a_1x+a_2x^2+\cdots+a_{t-1}x^{t-1}\pmod p
$$

其中，秘密值位于多项式常数项：

$$
s=f(0)
$$

选取 `n` 个不同的非零横坐标 `x_i`，计算对应份额值：

$$
y_i=f(x_i)\pmod p,\quad i=1,2,\cdots,n
$$

每个二元组：

$$
(x_i,y_i)
$$

构成一个份额。

由于 `t-1` 次多项式可以由任意 `t` 个点唯一确定，所以任意不少于 `t` 个合法份额可以恢复原始像素；少于 `t` 个份额无法唯一确定多项式，因此无法恢复原始图像。

---

### 2.2 拉格朗日插值恢复

恢复阶段获得 `t` 个合法份额：

$$
(x_1,y_1),(x_2,y_2),\cdots,(x_t,y_t)
$$

通过拉格朗日插值计算：

$$
f(0)=\left(\sum_{i=1}^{t}y_i l_i(0)\right)\bmod p
$$

其中拉格朗日基函数为：

$$
l_i(0)=\left(\prod_{\substack{j=1\\j\neq i}}^{t}\frac{-x_j}{x_i-x_j}\right)\bmod p
$$

最终恢复得到：

$$
s=f(0)
$$

对图像中每个像素执行上述过程，即可恢复整张图像。

---

### 2.3 块级 SHA-256 认证

传统 Shamir 秘密共享可以保证门限恢复，但不能判断份额是否被篡改。如果恢复方直接使用被篡改份额参与插值，恢复图像可能出现错误。

因此，本项目对每张份额图像进行分块，并为每个份额块生成 SHA-256 认证标签。

对于第 `i` 张份额图像中的第 `j` 个图像块，认证标签定义为：

$$
tag_{i,j}=SHA256(i\parallel j\parallel salt\parallel block_{i,j})
$$

其中：

- `i` 表示份额编号；
- `j` 表示图像块编号；
- `salt` 表示随机盐；
- `block_{i,j}` 表示第 `i` 张份额图像中的第 `j` 个块；
- `||` 表示拼接操作。

恢复时重新计算份额块标签，并与认证清单中的原始标签比较：

- 若标签一致，则该份额块合法；
- 若标签不一致，则该份额块被判定为篡改块。

---

### 2.4 局部自恢复机制

对于每一个图像块位置，系统统计该位置对应的合法份额块数量。

若合法份额数量不少于门限 `t`，则可以恢复该区域：

$$
\#ValidBlocks \geq t
$$

若合法份额数量低于门限 `t`，则该区域无法唯一恢复：

$$
\#ValidBlocks < t
$$

在默认参数：

$$
(t,n)=(3,5)
$$

下，系统最多可以容忍同一区域中：

$$
n-t=5-3=2
$$

张份额被篡改。也就是说：

- 若同一区域最多 2 张份额被篡改，则剩余 3 张合法份额，仍可恢复；
- 若同一区域 3 张份额被篡改，则剩余 2 张合法份额，低于门限，无法恢复。

---

## 3. 实验结果展示

### 3.1 份额图像预览

单张份额图像呈现近似噪声特征，无法直接观察出原始图像结构。

<p align="center">
  <img src="outputs/gradient_shapes/results/fig03_share_previews.svg" width="900">
</p>


<p align="center">
  <sub>图 2 Shamir 份额图像预览结果</sub>
</p>

从图中可以看出，5 张份额图像均呈现噪声特征，无法直接识别原始图像的几何结构或灰度变化。这说明单个存储节点即使获得一张份额，也难以恢复原图内容。

---

### 3.2 达到门限与低于门限的恢复结果

<p align="center">
  <img src="outputs/summary_all_images_success_failure.svg" width="720">
</p>


<p align="center">
  <sub>图 3 达到门限与低于门限条件下的恢复结果总览</sub>
</p>

实验结果表明，在默认参数：

$$
(t,n)=(3,5)
$$

下，6 张测试图像使用 3 张合法份额均可精确恢复，恢复结果与原图逐像素一致；当仅使用 2 张份额时，恢复结果呈现明显噪声，无法识别原始图像内容。

基础恢复实验结果如下：

| 图像名称 | 类型 | 3 份额恢复 MSE | 3 份额 PSNR | 3 份额完全一致 | 2 份额恢复 MSE | 2 份额 PSNR | 2 份额完全一致 |
|---|---|---:|---:|---|---:|---:|---|
| gradient_shapes | 灰度 | 0 | ∞ | 是 | 9526.58 | 8.34 | 否 |
| checker_circle | 灰度 | 0 | ∞ | 是 | 13177.79 | 6.93 | 否 |
| texture_blocks | 灰度 | 0 | ∞ | 是 | 6636.17 | 9.91 | 否 |
| synthetic_photo_like | 灰度 | 0 | ∞ | 是 | 6885.01 | 9.75 | 否 |
| color_gradient_shapes | RGB | 0 | ∞ | 是 | 11053.30 | 7.70 | 否 |
| color_texture | RGB | 0 | ∞ | 是 | 7393.73 | 9.44 | 否 |

平均结果：

$$
MSE_{2shares}=9112.10
$$

$$
PSNR_{2shares}=8.68\ dB
$$

该结果说明：低于门限时，无法恢复有效图像内容。

---

### 3.3 篡改检测与局部恢复结果

本项目设置两类篡改场景：

- **Case A：可恢复篡改场景**  
  同一区域中 2 张份额被篡改，剩余 3 张合法份额，达到门限。

- **Case B：不可恢复篡改场景**  
  同一区域中 3 张份额被篡改，剩余 2 张合法份额，低于门限。

<p align="center">
  <img src="outputs/summary_all_images_tamper_recovery.svg" width="720">
</p>


<p align="center">
  <sub>图 4 篡改检测与局部恢复结果总览</sub>
</p>

在 Case A 中，系统检测并剔除被篡改份额块后，仍可使用剩余合法份额精确恢复原图。

在 Case B 中，同一区域合法份额数量低于门限，因此系统不会盲目恢复，而是将对应区域标记为不可恢复。

篡改检测结果如下：

| 场景 | 被篡改份额数 | 被篡改块总数 | TP | FP | FN | TN | Precision | Recall | Accuracy |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| Case A | 2 | 50 | 50 | 0 | 0 | 1230 | 1.0000 | 1.0000 | 1.0000 |
| Case B | 3 | 75 | 75 | 0 | 0 | 1205 | 1.0000 | 1.0000 | 1.0000 |

其中：

$$
Precision=\frac{TP}{TP+FP}
$$

$$
Recall=\frac{TP}{TP+FN}
$$

$$
Accuracy=\frac{TP+TN}{TP+FP+FN+TN}
$$

实验结果表明，本文方案在两种篡改场景下均能够准确检测被篡改份额块，没有出现误报和漏报。

---

### 3.4 Baseline Shamir 与认证式恢复对比

普通 Shamir 恢复不进行 Hash 认证，也不剔除被篡改份额块，因此可能直接使用错误份额参与插值，导致恢复结果出错。

<p align="center">
  <img src="outputs/gradient_shapes/results/case_A_recoverable_two_tampered_shares/fig05_baseline_vs_authenticated.svg" width="720">
</p>


<p align="center">
  <sub>图 5 Baseline Shamir 与认证式恢复方案对比结果</sub>
</p>

从图中可以看到：

- Baseline Shamir 方案由于直接使用被篡改份额参与恢复，恢复结果与原图存在明显差异；
- 本文认证式方案先进行块级 Hash 校验，剔除非法份额块，再利用剩余合法份额恢复图像，因此恢复结果与原图一致。

定量对比如下：

| 图像名称 | Baseline MSE | Baseline PSNR | Baseline 是否完全恢复 | 本文方案 MSE | 本文方案是否完全恢复 |
|---|---:|---:|---|---:|---|
| gradient_shapes | 730.26 | 19.50 | 否 | 0 | 是 |
| checker_circle | 731.00 | 19.49 | 否 | 0 | 是 |
| texture_blocks | 652.42 | 19.99 | 否 | 0 | 是 |
| synthetic_photo_like | 580.52 | 20.49 | 否 | 0 | 是 |
| color_gradient_shapes | 845.66 | 18.86 | 否 | 0 | 是 |
| color_texture | 648.11 | 20.01 | 否 | 0 | 是 |

平均结果：

$$
MSE_{Baseline}=697.99
$$

$$
MSE_{Authenticated}=0
$$

说明块级认证和非法块剔除机制能够有效提升篡改场景下的恢复可靠性。

---

### 3.5 不同篡改比例实验

<p align="center">
  <img src="outputs/gradient_shapes/results/ratio_experiment/fig06_recovery_rate_vs_tamper_ratio.svg" width="560">
</p>


<p align="center">
  <sub>图 6 不同篡改比例下的可恢复像素比例</sub>
</p>
<p align="center">
  <img src="outputs/gradient_shapes/results/ratio_experiment/fig07_psnr_vs_tamper_ratio.svg" width="560">
</p>


<p align="center">
  <sub>图 7 不同篡改比例下的 PSNR</sub>
</p>

随着篡改比例增加，合法份额数量低于门限的区域逐渐增多，因此可恢复像素比例下降，MSE 上升，PSNR 下降。

不同篡改比例实验结果如下：

| 篡改比例 | 平均 MSE | 平均 PSNR | 平均可恢复像素比例 | 完全恢复比例 | 平均恢复时间/s |
|---|---:|---:|---:|---:|---:|
| 0% | 0.00 | 99.00 | 1.0000 | 1.0000 | 0.0180 |
| 5% | 1011.85 | 18.22 | 0.9492 | 0.0000 | 0.0179 |
| 10% | 2030.19 | 15.18 | 0.8984 | 0.0000 | 0.0170 |
| 20% | 4014.98 | 12.22 | 0.8008 | 0.0000 | 0.0161 |
| 30% | 6172.97 | 10.33 | 0.6992 | 0.0000 | 0.0149 |
| 40% | 8157.77 | 9.12 | 0.6016 | 0.0000 | 0.0135 |

无篡改时，理论上：

$$
MSE=0
$$

$$
PSNR=+\infty
$$

为了便于绘图，实验程序将无穷大 PSNR 截断显示为 99 dB。

---

### 3.6 不同门限参数实验

<p align="center">
  <img src="outputs/gradient_shapes/results/parameter_experiment/fig09_generation_time_different_parameters.svg" width="560">
</p>


<p align="center">
  <sub>图 8 不同门限参数下的份额生成时间</sub>
</p>

<p align="center">
  <img src="outputs/gradient_shapes/results/parameter_experiment/fig10_recovery_time_different_parameters.svg" width="560">
</p>

<p align="center">
  <sub>图 9 不同门限参数下的恢复时间</sub>
</p>

不同门限参数实验结果如下：

| 参数 | 可容忍损坏或丢失份额数 | 平均份额生成时间/s | 平均恢复时间/s | 恢复 MSE | 是否精确恢复 |
|---|---:|---:|---:|---:|---|
| t=2, n=3 | 1 | 0.0111 | 0.0040 | 0 | 是 |
| t=3, n=5 | 2 | 0.0237 | 0.0055 | 0 | 是 |
| t=4, n=6 | 2 | 0.0356 | 0.0070 | 0 | 是 |
| t=5, n=8 | 3 | 0.0548 | 0.0073 | 0 | 是 |

从结果可以看出，所有参数组合均能实现精确恢复。随着 `n` 增大，需要生成的份额数量增加，份额生成时间上升；随着 `t` 增大，恢复时参与插值的份额数量增加，恢复时间整体上升。

对于本实验场景：

$$
(t,n)=(3,5)
$$

在恢复门限、容错能力和计算开销之间取得了较好的平衡。

---

## 4. 评价指标

### 4.1 MSE

均方误差 MSE 用于衡量恢复图像和原图之间的像素差异：

$$
MSE=\frac{1}{mn}\sum_{i=1}^{m}\sum_{j=1}^{n}\left(I(i,j)-I'(i,j)\right)^2
$$

其中，`I` 表示原始图像，`I'` 表示恢复图像。

---

### 4.2 PSNR

峰值信噪比 PSNR 定义为：

$$
PSNR=10\log_{10}\frac{255^2}{MSE}
$$

当：

$$
MSE=0
$$

时，恢复图像与原图完全一致，此时：

$$
PSNR=+\infty
$$

---

### 4.3 exact_match

`exact_match` 用于判断恢复图像与原始图像是否逐像素完全一致：

$$
exact\_match=
\begin{cases}
true, & I(i,j)=I'(i,j),\ \forall i,j\\
false, & \exists i,j,\ I(i,j)\neq I'(i,j)
\end{cases}
$$

---

### 4.4 可恢复像素比例

可恢复像素比例用于衡量恢复图像中能够通过合法份额恢复的像素占比。

在 Case B 中，每张图像被划分为 256 个块，中心区域有 25 个块不可恢复，因此不可恢复比例为：

$$
\frac{25}{256}=0.09765625
$$

可恢复比例为：

$$
1-\frac{25}{256}=0.90234375
$$

实验结果中可恢复像素比例为 0.9023，与理论值一致。

---

## 5. 目录结构

```text
authenticated-shamir-image-secret-sharing/
├── assets/             项目框架图
├── data/               实验图像数据
├── outputs/            已生成的实验结果
├── reports/            课程报告 docx/pdf
├── scripts/            一键运行脚本
├── src/                Python 源码
├── .gitignore          Git 忽略规则
├── README.md           项目说明
└── requirements.txt    Python 依赖
```

------

## 6. 文件说明

```text
src/make_dataset.py     生成实验用图像数据
src/shamir.py           Shamir 分图与恢复算法
src/auth.py             份额块认证、校验和认证式恢复
src/tamper.py           份额篡改模拟
src/metrics.py          MSE、PSNR、exact_match 等指标
src/plot_utils.py       图像保存和绘图工具
src/experiment.py       实验主程序

scripts/run_all.bat     Windows 一键运行脚本
scripts/run_all.sh      Linux/macOS 一键运行脚本

data/*.png              实验输入图像
outputs/                实验输出目录
reports/*.docx          课程报告 Word 文件
reports/*.pdf           课程报告 PDF 文件
assets/frame.png        系统框架图
```

------

## 7. 环境要求

建议使用 Python 3.9 或更高版本。

安装依赖：

```bash
pip install -r requirements.txt
```

依赖包：

```text
numpy
pillow
matplotlib
```

------

## 8. 运行方式

请在项目根目录下运行命令。

Windows：

```powershell
.\scripts\run_all.bat
```

Linux / macOS：

```bash
bash scripts/run_all.sh
```

也可以手动运行：

```bash
python src/make_dataset.py
python src/experiment.py --mode all --t 3 --n 5 --block-size 16 --repeats 5
```

常用参数说明：

```text
--mode        gray、color 或 all
--t           恢复门限
--n           份额总数
--size        图像尺寸，默认 256
--block-size  认证块大小，默认 16
--repeats     随机实验重复次数
--output      输出目录，默认 outputs
```

示例：

```bash
python src/experiment.py --mode gray --t 3 --n 5 --block-size 16 --repeats 3
```

------

## 9. 输入数据

运行：

```bash
python src/make_dataset.py
```

`data/` 目录中会生成以下图像：

```text
gradient_shapes.png
checker_circle.png
texture_blocks.png
synthetic_photo_like.png
color_gradient_shapes.png
color_texture.png
```

其中前四张为灰度图，后两张为 RGB 彩色图。

------

## 10. 输出结果

实验结果保存在 `outputs/` 目录中。每张输入图像会对应一个子目录，例如：

```text
outputs/gradient_shapes/
├── auth/               块级认证清单
├── results/            恢复图、差异图、篡改检测图和曲线图
├── shares/             份额 .npy 文件和份额预览图
└── metrics_basic.json  基础恢复指标
```

总览结果位于：

```text
outputs/summary_all_images_success_failure.png
outputs/summary_all_images_tamper_recovery.png
outputs/metrics_all_experiments.json
```

常用图像结果包括：

```text
fig01_basic_recovery_success.png
fig02_threshold_failure.png
fig03_share_previews.png
fig04_tamper_detection_and_recovery.png
fig05_baseline_vs_authenticated.png
fig06_recovery_rate_vs_tamper_ratio.png
fig07_psnr_vs_tamper_ratio.png
fig08_runtime_vs_tamper_ratio.png
fig09_generation_time_different_parameters.png
fig10_recovery_time_different_parameters.png
```

------

## 11. 实现细节说明

本项目使用有限域：

$$
p=257
$$

份额值范围可能为：

$$
0 \leq y_i \leq 256
$$

而普通 8-bit PNG 只能保存：

$$
0 \leq pixel \leq 255
$$

因此：

- `.npy` 文件保存精确份额，用于恢复计算；
- `share_x_preview.png` 只是份额预览图，不参与恢复；
- 论文和 README 中展示的份额图仅用于观察噪声外观。

------

## 12. 项目特点

- 使用 Shamir 门限秘密共享实现图像分散存储；
- 使用有限域 `p=257` 保证 8-bit 像素值可直接参与运算；
- 使用 `.npy` 保存完整份额，避免 256 被 PNG 截断；
- 使用 SHA-256 实现块级完整性认证；
- 支持篡改检测、篡改定位和非法份额剔除；
- 支持局部自恢复和不可恢复区域标记；
- 支持灰度图像和 RGB 彩色图像；
- 提供完整实验图、指标 JSON 和课程报告；
- 可一键复现实验结果。

------

## 13. 结论

实验结果表明，在默认参数：

$$
(t,n)=(3,5)
$$

下，本文方案能够实现以下目标：

1. 任意 3 张合法份额可精确恢复原图；
2. 少于 3 张份额无法恢复有效图像内容；
3. 块级 SHA-256 认证能够准确检测份额篡改；
4. 同一区域 2 张份额被篡改时仍可精确恢复；
5. 同一区域 3 张份额被篡改时能够准确标记不可恢复区域；
6. 认证式恢复相比普通 Shamir 恢复具有更好的抗篡改能力；
7. 方案可扩展到 RGB 彩色图像场景。

总体来看，本项目在传统 Shamir 图像秘密共享的基础上增加了块级认证和局部恢复能力，能够同时支持图像机密性保护、门限恢复、篡改检测和局部自恢复，适用于分布式图像存储、敏感图像备份和多方协作恢复等场景。
