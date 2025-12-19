# HMamba 

<div align="center">

**HMamba** 是一个基于深度学习的智能育种系统，通过结合 Mamba 架构和环境条件化技术（AdaLN），实现对植物基因型-环境（G×E）交互的精准建模和优化设计。

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0+-ee4c2c.svg)](https://pytorch.org/)

</div>

---

## 📋 目录

- [项目简介](#项目简介)
- [核心特性](#核心特性)
- [技术架构](#技术架构)
- [安装指南](#安装指南)
- [快速开始](#快速开始)
- [使用指南](#使用指南)
- [数据格式](#数据格式)
- [性能指标](#性能指标)
- [常见问题](#常见问题)
- [项目结构](#项目结构)
- [引用](#引用)
- [许可证](#许可证)

---

## 项目简介

### 研究背景

在现代作物育种中，基因型与环境的交互作用（G×E interaction）是影响作物性状表现的关键因素。传统育种方法难以系统性地考虑这种复杂交互，导致育种效率低下。本项目旨在通过深度学习技术，建立环境条件化的基因型-表型预测模型，并实现智能化的基因型优化设计。

### 核心创新点

1. **环境条件化建模**: 首次将 AdaLN（Adaptive Layer Normalization）应用于基因组预测，实现环境特异性的模型参数动态调整
2. **高效序列建模**: 采用 Mamba 架构处理大规模 SNP 数据（5,000 个位点），时间复杂度为 O(L)，优于 Transformer 的 O(L²)
3. **智能优化设计**: 将遗传算法与深度学习模型结合，实现考虑生物学约束的基因型优化
4. **G×E 交互解析**: 基于梯度显著性分析，定量评估不同环境下 SNP 的贡献差异

### 应用场景

- **精准育种**: 针对特定环境条件设计最优基因型
- **品种评估**: 预测候选品种在不同环境下的表现
- **基因功能研究**: 识别环境特异性的关键功能基因


---

## 核心特性

- ✅ **可视化界面**: 提供直观的 GUI 界面，支持全流程操作

---

## 技术架构

### 1. HMamba-GxE 模型架构

```
输入: [SNP 序列 (5000), 环境值 (1)]
    ↓
环境编码器 (MLP: 1 → 96 → 192)
    ↓ (生成 scale & shift 向量)
SNP 嵌入层 (5000 → 96)
    ↓
Mamba 块 × 4 (AdaLN 条件化)
    ├─ LayerNorm
    ├─ AdaLN: x * (1 + scale) + shift
    ├─ Mamba Core (线性复杂度 O(L))
    └─ Residual Connection
    ↓
全局平均池化
    ↓
预测头 (96 → 48 → 1)
    ↓
输出: 表型预测值
```

#### 核心组件

**1. 环境编码器**
- 作用: 为每个 Mamba 块生成环境特异性的仿射变换参数

**2. Mamba 块**
- 数量: 4 层
- 模型维度 (d_model): 96
- 扩展因子 (expand): 2（内部维度 192）
- 卷积核大小: 3（深度可分离卷积）
- 激活函数: SiLU (Swish)
- **关键**: AdaLN 条件化确保环境信息充分融合

**3. 预测头**
- 结构: Linear(96, 48) → SiLU → Dropout(0.25) → Linear(48, 1)
- 输出: 单一表型值（开花时间）

### 2. 遗传算法

#### 算法流程

1. 初始化种群（随机生成 200 个基因型）
2. 适应度评估（模型预测表型值）
3. 选择（锦标赛选择，tournament_size=3）
4. 交叉（单点交叉，crossover_rate=70%）
5. 变异（位翻转变异，mutation_rate=1%）
6. 约束检查（过滤不可行解）
7. 重复 2-6 直到 150 代

#### 约束条件

- **稀有等位基因比例**: ≤ 5%
- **汉明距离**: ≤ 30%（相对于种群平均）
- **等位基因比例**: 3% - 8%

这些约束确保生成的基因型：
- 生物学可行（避免过多稀有变异）
- 与现有种质接近（易于育种实现）
- 遗传多样性合理

### 3. G×E 交互分析

#### 分析方法

基于梯度的 SNP 重要性分析：

```python
# 对每个环境条件
for env in [0.4, 1.0]:  # 10°C, 16°C
    # 计算梯度
    gradients = model.compute_gradient(genotypes, env)

    # SNP 重要性 = 梯度绝对值
    importance = abs(gradients)

    # 选择 Top-K SNP
    top_snps = argsort(importance)[:100]
```

#### 输出指标

1. **每个环境的 Top-100 重要 SNP**
2. **Jaccard 相似度**:
   ```
   J = |SNPs_env1 ∩ SNPs_env2| / |SNPs_env1 ∪ SNPs_env2|
   ```
   - J > 0.7: G×E 交互弱
   - 0.3 < J < 0.7: 中等交互
   - J < 0.3: 强交互

3. **环境特异性 SNP 比例**: 1 - J

---

## 安装指南

### 环境要求

- Python 3.8+
- PyTorch 2.0+
- CUDA 11.0+ (推荐 GPU 训练)
- 操作系统: Linux / macOS / Windows

### 安装步骤

1. **克隆仓库**
```bash
git clone https://github.com/larkinliuhuan/HMamba.git
cd HMamba
```

2. **安装依赖**
```bash
pip install -r requirements.txt
```

3. **（可选）安装 Mamba 核心模块**
```bash
pip install mamba-ssm
```

4. **验证安装**
```bash
python -c "import torch; print(f'PyTorch: {torch.__version__}')"
python -c "import torch; print(f'CUDA: {torch.cuda.is_available()}')"
```

---

## 快速开始

### 方法 1: GUI 界面（推荐初学者）

```bash
cd HMamba/gui
python simple_gui_launcher.py
```

在 GUI 中可以完成：
- ✅ 模型训练
- ✅ G×E 交互分析
- ✅ 基因型优化设计
- ✅ 结果可视化

### 方法 2: Python API

#### 1. 训练模型

```python
from src.model_simple import SimpleHMambaGxE
from src.trainer_improved import ImprovedTrainer
from data.dataloader_arabidopsis import load_arabidopsis_data

# 加载数据
train_loader, val_loader, test_loader, scaler = load_arabidopsis_data(
    data_dir='./data',
    n_snps=5000,
    batch_size=32,
    random_seed=42
)

# 创建模型
model = SimpleHMambaGxE(
    seq_length=5000,
    d_model=96,
    n_layers=4,
    dropout=0.25
)

# 训练
trainer = ImprovedTrainer(
    model=model,
    train_loader=train_loader,
    val_loader=val_loader,
    learning_rate=5e-4,
    weight_decay=0.1,
    patience=15,
    device='cuda'
)

history = trainer.train(epochs=100)
```

#### 2. G×E 分析

```python
from src.explainability_v2 import GxEAnalyzer

analyzer = GxEAnalyzer(model=model, device='cuda')

results = analyzer.analyze_gxe_interaction(
    genotypes=test_genotypes,
    env1=0.4,  # 10°C
    env2=1.0,  # 16°C
    top_k=100
)

print(f"Jaccard 相似度: {results['jaccard_similarity']:.3f}")
print(f"共享 SNPs: {len(results['shared_snps'])}")
```

#### 3. 遗传算法优化

```python
from src.genetics_v2 import GeneticOptimizer

optimizer = GeneticOptimizer(
    model=model,
    population_size=200,
    n_generations=150,
    device='cuda'
)

best_genotype, best_fitness, history = optimizer.optimize(
    target_environment=0.4,  # 10°C
    constraints={
        'max_rare_allele_ratio': 0.05,
        'max_hamming_distance': 0.3
    }
)

print(f"最佳适应度: {best_fitness:.4f}")
```

---

### GUI 界面详细说明

#### 模块 1: 模型训练

1. **数据加载**
   - 点击"加载数据"按钮
   - 系统自动加载 1001 Genomes 数据
   - 显示数据统计信息（样本数、SNP 数）

2. **训练参数设置**
   - Epochs: 建议 100
   - Batch Size: 32（可根据 GPU 内存调整）
   - Learning Rate: 5e-4
   - Dropout: 0.25

3. **开始训练**
   - 点击"开始训练"
   - 实时显示训练曲线（Loss 和 R²）
   - 自动保存最佳模型

#### 模块 2: G×E 交互分析

1. **加载训练好的模型**
2. **设置分析参数**
   - 环境 1: 10°C (0.4)
   - 环境 2: 16°C (1.0)
   - Top-K SNPs: 100
3. **运行分析**
4. **查看结果**
   - Manhattan 图：SNP 重要性分布
   - Venn 图：环境间 SNP 重叠
   - 报告：Jaccard 相似度、特异性 SNP 列表

#### 模块 3: 基因型优化

1. **设置目标环境**（如 10°C = 0.4）
2. **配置 GA 参数**
   - 种群大小: 200
   - 进化代数: 150
   - 交叉率: 0.7
   - 变异率: 0.01
3. **设置约束条件**
4. **运行优化**
5. **查看结果**
   - 收敛曲线
   - 最优基因型
   - 预测表型值

---

## 数据格式

### SNP 数据

**格式**: CSV 文件，HDF5 格式

**CSV 示例**:
```csv
accession_id,snp1,snp2,snp3,...,snp5000
6909,0,1,0,...,1
9057,1,0,1,...,0
...
```

**编码规则**:
- `0`: 参考等位基因（Reference allele）
- `1`: 替代等位基因（Alternative allele）

### 表型数据

**格式**: CSV 文件

**示例**:
```csv
accession_id,phenotype_value
6909,45.2
9057,38.7
...
```

**说明**:
- `phenotype_value`: 开花时间（天数）
- 需要两个文件：10°C 环境和 16°C 环境

### 环境编码

| 温度 | 归一化值 | 说明 |
|------|----------|------|
| 10°C | 0.4 | 低温环境 |
| 16°C | 1.0 | 对照环境 |
---

## 常见问题

### 安装问题

**Q: 如何安装 Mamba 模块?**

A: Mamba 需要从源码安装：
```bash
pip install mamba-ssm
```

如果遇到编译错误，确保安装了 CUDA 开发工具：
```bash
# Ubuntu/Debian
sudo apt-get install nvidia-cuda-toolkit

# 验证
nvcc --version
```

**Q: CUDA 版本不兼容怎么办?**

A: 确保 PyTorch 和 CUDA 版本匹配：
```bash
# 查看 CUDA 版本
nvidia-smi

# 安装对应的 PyTorch (以 CUDA 11.8 为例)
pip install torch --index-url https://download.pytorch.org/whl/cu118
```

### 数据问题

**Q: 如何准备自己的数据?**

A: 数据格式要求：
- **SNP 文件**: CSV 格式，第一列为样本 ID，其余列为 SNP 位点（0/1 编码）
- **表型文件**: CSV 格式，列包括 `accession_id, phenotype_value`
- **环境编码**: 归一化到 [0, 1] 区间

**Q: 支持其他作物吗?**

A: 支持！只需准备相应格式的基因型和表型数据即可。模型架构是通用的。

### 训练问题

**Q: 训练很慢怎么办?**

A: 优化建议：
- 使用 GPU 加速（必须）
- 减小 `batch_size`（如 16 或 8）
- 减少 SNP 数量（通过 `n_snps` 参数）
- 使用 mixed precision 训练

**Q: 过拟合严重?**

A: 解决方案：
- 增加 Dropout 比例（0.25 → 0.3）
- 减少模型层数（4 → 2 或 3）
- 增加 weight decay（0.1 → 0.2）
- 使用早停（Early Stopping）

**Q: 模型不收敛?**

A: 检查：
- 学习率是否过大（降低到 1e-4）
- 数据是否标准化
- 梯度是否爆炸（检查梯度裁剪）

---

## 项目结构

```
HMamba/
├── main.py                        # 项目入口点 (CLI)
├── setup.py                       # pip 安装脚本
├── requirements.txt               # Python 依赖包
├── LICENSE                        # MIT 许可证
├── README.md                      # 项目说明文档
├── .gitignore                     # Git 忽略规则
│
├── src/                           # 核心源代码
│   ├── __init__.py               # 包初始化
│   ├── model_simple.py           # HMamba-GxE 模型定义
│   ├── trainer_improved.py       # 模型训练器
│   ├── genetics_v2.py            # 遗传算法实现
│   └── explainability_v2.py      # G×E 交互分析
│
├── data/                          # 数据处理模块
│   └── dataloader_arabidopsis.py # 拟南芥数据加载器
│
├── configs/                       # 配置文件目录
│   ├── default.yaml              # 默认训练配置
│   └── experiment.yaml           # 实验配置模板
│
├── scripts/                       # 工具脚本
│   ├── preprocess_data.py        # 数据预处理
│   ├── evaluate_model.py         # 模型评估
│   └── run_baseline_comparison.py # 基线模型对比
│
├── gui/                           # 图形用户界面
│   ├── hyper_mamba_gui.py        # 主 GUI 界面
│   └── simple_gui_launcher.py    # GUI 启动器
│
├── checkpoints/                   # 模型检查点 (gitignored)
└── results/                       # 实验结果 (gitignored)
```

---

## 引用

如果本项目对您的研究有帮助，请引用。


```

---


## 联系方式

如有问题或建议，欢迎联系：

- 📧 Email: liuhuan01@139.com
- 🐛 GitHub Issues: [HMamba Issues](https://github.com/larkinliuhuan/HMamba/issues)
- 💬 讨论: [GitHub Discussions](https://github.com/larkinliuhuan/HMamba/discussions)

---

## 致谢

感谢以下项目和数据集的支持：

- [1001 Genomes Project](https://1001genomes.org/) - 拟南芥基因组数据
- [Mamba](https://github.com/state-spaces/mamba) - 状态空间模型架构
- [PyTorch](https://pytorch.org/) - 深度学习框架

---
