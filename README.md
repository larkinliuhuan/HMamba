# HMamba
**Hyper-Mamba: Integrating Selective State Space Models and Hypernetworks for G×E Modeling and In Silico Genotype Design**

<div align="center">

A deep-learning framework for **genotype × environment (G×E)** modeling, **QTL effect extraction**, and **in silico genotype design** (virtual breeding), built around **Mamba selective state space models (SSM)** and an **environment-conditioned hypernetwork**.

[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](https://opensource.org/licenses/MIT)
[![Python 3.8+](https://img.shields.io/badge/python-3.8+-blue.svg)](https://www.python.org/downloads/)
[![PyTorch](https://img.shields.io/badge/PyTorch-2.0+-ee4c2c.svg)](https://pytorch.org/)

</div>

---

## 🔎 What is HMamba?

**HMamba** targets a central challenge in modern plant breeding: accurately modeling **high-dimensional genomic markers** together with **environmental variation**, where **G×E interactions** can substantially reshape genetic effects.

HMamba introduces:

- **Mamba-SSM backbone** to model long SNP sequences with **linear-time** scaling.
- **Environment hypernetwork (HyperNet)** to convert environment variables (e.g., temperature) into **learned modulation parameters** that dynamically regulate the backbone, making the environment a **regulatory factor** rather than a simple appended covariate.
- **Post-hoc QTL effect extraction** via **allele-flip perturbation** and significance testing, enabling Manhattan-plot style genome-wide signals.
- **In silico genotype design** by coupling the trained predictor with a **genetic algorithm (GA)** under biological constraints.
- A **Tkinter-based GUI** to provide a practical, interactive decision-support workflow.

---

## ✨ Key results (Arabidopsis flowering time example)

On Arabidopsis flowering time measured at **10°C** and **16°C**:

- With genotype + environment modeling, HMamba achieves **R² ≈ 0.679** on the test set (Pearson r ≈ 0.83), with **RMSE ≈ 0.569** and **MAE ≈ 0.409**.
- Without environment input, performance drops to **R² ≈ 0.537**, demonstrating the value of explicit G×E modeling.
- HMamba identifies both **stable QTLs** (consistent across environments) and **environment-specific QTLs**, with key-SNP overlap (Jaccard) around **0.6** between 10°C and 16°C.
- In silico genotype design yields candidates predicted to flower **earlier than natural accessions** in the target environment, while maintaining feasibility via constraints.

> Note: Numerical values reflect the experimental settings and evaluation protocol described in the accompanying manuscript.

---

## 🧠 Method overview

### Pipeline (predict → interpret → design)

1. **Predict** phenotype from (genotype, environment) using HMamba  
2. **Interpret** genome-wide effects by allele-flip perturbations (Manhattan / QTL stability)
3. **Design** ideal genotypes by GA optimization under constraints

---

## 🧬 Data & preprocessing (as described in the manuscript)

- **Species**: *Arabidopsis thaliana*
- **Genotypes**: 1001 Genomes Project SNPs (imputed), encoded as **0/1** (biallelic, highly homozygous lines)
- **Phenotype**: flowering time (FT) measured at **10°C** and **16°C**
- **Quality control**:
  - Align genotype and phenotype by accession ID
  - Remove unmatched accessions and extreme outliers (|z| > 3) within each environment
- **Final set**: **199** accessions × **2** environments = **398** G×E samples
- **Marker selection**:
  - Randomly sample **m = 5000** SNPs from genome-wide biallelic SNPs with fixed seed (**seed = 42**)
  - Sort by chromosomal physical position to form an ordered SNP sequence
- **Phenotype normalization**:
  - Standardize FT **within each environment** (mean 0, std 1)

---

## 🏗️ Model architecture

### 1) Mamba selective state space backbone (Mamba-SSM)

- Treat ordered SNPs as a **sequence** and use a **state space recurrence** to capture long-range dependencies.
- Mamba uses **input-dependent gating** to selectively keep or forget information across the sequence, enabling scalable long-sequence modeling.

### 2) Environment hypernetwork (HyperNet)

- Encode environment `E` (e.g., temperature) into an embedding `e`.
- A small MLP hypernetwork maps `e → θ(E)` (vectors/matrices).
- These outputs **modulate** the backbone parameters/features (e.g., via Hadamard product scaling), so the environment becomes a learned regulator of genetic effects.

### 3) Training objective

- Regression with **MSE loss** on standardized phenotype.

### 4) Training configuration (manuscript settings)

| Item | Value |
|---|---|
| Input SNPs | 5000 (0/1) |
| d_model | 96 |
| Dropout | 0.25 |
| Optimizer | AdamW |
| Learning rate | 5e-4 |
| Weight decay | 0.01 |
| Batch size | 16 |
| Max epochs | 100 (with early stopping) |

---

## ✅ Evaluation protocol

To prevent information leakage, splitting is done at the **accession (genotype) level**:

- The same accession’s measurements at 10°C and 16°C must remain in the same fold.
- **5-fold cross-validation** on 199 accessions.
- Metrics: **R²** (primary), plus **RMSE** and **MAE**.

---

## 🧪 QTL effect extraction (allele-flip perturbation)

After training, HMamba extracts SNP effects by:

1. For each SNP position `j`, **flip allele** for all individuals (0↔1) under a fixed environment `E`.
2. Compute the change in prediction and average across individuals → per-locus effect.
3. Perform a **one-sample t-test** on per-individual effect to obtain a p-value.
4. Plot **−log10(p)** across genome (Manhattan-like visualization).

By comparing effects between 10°C and 16°C:

- **Stable QTLs**: significant in both environments with consistent direction/magnitude.
- **Environment-specific QTLs**: significant only in one environment or with divergent effects.

---

## 🧬 In silico genotype design (HMamba × Genetic Algorithm)

To design a genotype for a target environment:

- Represent a genotype as a **binary string** of length `m` (SNPs).
- **Initialize** a population from real accessions (biologically feasible starting points).
- Use:
  - **Selection** based on predicted phenotype fitness
  - **Crossover** (single/multi-point recombination)
  - **Mutation** (low-probability bit flips; e.g., per-bit ~0.1% as described)
- Apply **constraints** to filter infeasible offspring (e.g., avoid unrealistic combinations, enforce similarity bounds to natural lines, etc.).
- Iterate for hundreds of generations until convergence; export best candidates.

> The default GA settings are configurable in code; the manuscript emphasizes feasibility via biologically motivated constraints.

---

## 🖥️ GUI (Tkinter decision-support system)

The GUI integrates the full workflow:

- **Dashboard**: model status, progress, and key metrics (R² / RMSE)
- **Training**: load data, configure hyperparameters, visualize loss curves/logs
- **Prediction**: predict phenotype for new genotypes under chosen environments
- **G×E / QTL analysis**: Manhattan plot, cross-environment comparison, stability summaries
- **Genotype design**: configure GA, monitor convergence, export candidate genotypes
- **Reporting**: export figures and tables for papers/reports

---

## ⚙️ Installation

### Requirements

- Python 3.8+
- PyTorch 2.0+
- (Recommended) CUDA-enabled GPU
- Mamba implementation package (`mamba-ssm`)

### Install

```bash
git clone https://github.com/larkinliuhuan/HMamba.git
cd HMamba
pip install -r requirements.txt
pip install mamba-ssm
```

---

## 🚀 Quick start

### 1) Run the GUI

```bash
python gui/simple_gui_launcher.py
```

### 2) (Optional) Train / evaluate via scripts

Please refer to `main.py` and `scripts/` for training/evaluation entrypoints.  
If your local repository differs, align the command with your current project layout.

---

## 🧾 Reproducibility

- SNP sampling fixed with `seed = 42`.
- CV split is by accession (genotype-level).
- Environment-wise phenotype standardization is required to match the reported protocol.

---

## 📌 Citation

If you use HMamba in your work, please cite the associated manuscript:

**Liu H., Zhang J., Wang J., Zhou G.**  
*HMamba: Integrating State Space Models and Hypernetworks for G×E Modeling and In Silico Genotype Design.*

---

## 📬 Contact

- Correspondence: **zhangji@ca.cn**
- Maintainer: **Huan Liu**
- Issues: GitHub Issues in this repository

---

## 📄 License

This project is released under the **MIT License**.
