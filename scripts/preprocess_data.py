#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Data Preprocessing Script for HMamba-GxE

This script handles:
1. Loading raw SNP data from VCF or HDF5 files
2. SNP filtering and selection
3. Environment encoding
4. Data normalization
5. Train/val/test splitting
"""

import argparse
import numpy as np
import pandas as pd
import h5py
from pathlib import Path
from sklearn.model_selection import train_test_split
from sklearn.preprocessing import StandardScaler
import json


def parse_args():
    parser = argparse.ArgumentParser(description="Preprocess genomic data for HMamba-GxE")
    parser.add_argument("--input", type=str, required=True,
                        help="Input data file (HDF5 or CSV)")
    parser.add_argument("--output", type=str, required=True,
                        help="Output HDF5 file path")
    parser.add_argument("--n-snps", type=int, default=5000,
                        help="Number of SNPs to select")
    parser.add_argument("--train-ratio", type=float, default=0.7,
                        help="Training set ratio")
    parser.add_argument("--val-ratio", type=float, default=0.15,
                        help="Validation set ratio")
    parser.add_argument("--seed", type=int, default=42,
                        help="Random seed")
    return parser.parse_args()


def load_data(input_path: str) -> tuple:
    """Load data from HDF5 or CSV file."""
    input_path = Path(input_path)

    if input_path.suffix in [".h5", ".hdf5"]:
        with h5py.File(input_path, "r") as f:
            genotypes = f["genotypes"][:]
            phenotypes = f["phenotypes"][:]
            environments = f["environments"][:] if "environments" in f else None
            accession_ids = f["accession_ids"][:] if "accession_ids" in f else None
    elif input_path.suffix == ".csv":
        df = pd.read_csv(input_path)
        # Assume first column is ID, last two are phenotype and environment
        genotypes = df.iloc[:, 1:-2].values
        phenotypes = df.iloc[:, -2].values
        environments = df.iloc[:, -1].values
        accession_ids = df.iloc[:, 0].values
    else:
        raise ValueError(f"Unsupported file format: {input_path.suffix}")

    return genotypes, phenotypes, environments, accession_ids


def select_snps(genotypes: np.ndarray, n_snps: int, method: str = "variance") -> tuple:
    """
    Select top SNPs based on specified method.

    Args:
        genotypes: (n_samples, n_total_snps)
        n_snps: Number of SNPs to select
        method: Selection method ("variance", "maf", "random")

    Returns:
        selected_genotypes, selected_indices
    """
    n_total = genotypes.shape[1]

    if n_snps >= n_total:
        return genotypes, np.arange(n_total)

    if method == "variance":
        # Select SNPs with highest variance
        variances = np.var(genotypes, axis=0)
        indices = np.argsort(variances)[-n_snps:]
    elif method == "maf":
        # Select SNPs with MAF closest to 0.5 (most informative)
        maf = np.mean(genotypes, axis=0)
        maf_score = np.abs(maf - 0.5)
        indices = np.argsort(maf_score)[:n_snps]
    elif method == "random":
        indices = np.random.choice(n_total, n_snps, replace=False)
    else:
        raise ValueError(f"Unknown selection method: {method}")

    indices = np.sort(indices)
    return genotypes[:, indices], indices


def encode_environment(env_values: np.ndarray) -> np.ndarray:
    """
    Encode environment values.

    Mapping:
        10°C -> 0.4
        16°C -> 1.0
    """
    env_encoded = np.zeros_like(env_values, dtype=np.float32)

    # Handle different input formats
    if np.issubdtype(env_values.dtype, np.floating):
        # Already encoded or temperature values
        unique_vals = np.unique(env_values)
        if len(unique_vals) == 2:
            if 10 in unique_vals or 16 in unique_vals:
                # Raw temperature values
                env_encoded[env_values == 10] = 0.4
                env_encoded[env_values == 16] = 1.0
            else:
                # Assume already encoded
                env_encoded = env_values
    else:
        # String or categorical
        env_encoded[env_values == "10C"] = 0.4
        env_encoded[env_values == "16C"] = 1.0

    return env_encoded


def normalize_phenotypes(phenotypes: np.ndarray) -> tuple:
    """
    Z-score normalize phenotypes.

    Returns:
        normalized_phenotypes, mean, std
    """
    mean = np.mean(phenotypes)
    std = np.std(phenotypes)
    normalized = (phenotypes - mean) / std
    return normalized, mean, std


def create_splits(n_samples: int, train_ratio: float, val_ratio: float,
                  seed: int) -> tuple:
    """Create train/val/test split indices."""
    indices = np.arange(n_samples)
    np.random.seed(seed)
    np.random.shuffle(indices)

    n_train = int(n_samples * train_ratio)
    n_val = int(n_samples * val_ratio)

    train_idx = indices[:n_train]
    val_idx = indices[n_train:n_train + n_val]
    test_idx = indices[n_train + n_val:]

    return train_idx, val_idx, test_idx


def save_processed_data(output_path: str, genotypes: np.ndarray,
                        phenotypes: np.ndarray, environments: np.ndarray,
                        train_idx: np.ndarray, val_idx: np.ndarray,
                        test_idx: np.ndarray, metadata: dict):
    """Save processed data to HDF5 file."""
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    with h5py.File(output_path, "w") as f:
        # Data arrays
        f.create_dataset("genotypes", data=genotypes, compression="gzip")
        f.create_dataset("phenotypes", data=phenotypes)
        f.create_dataset("environments", data=environments)

        # Split indices
        f.create_dataset("train_indices", data=train_idx)
        f.create_dataset("val_indices", data=val_idx)
        f.create_dataset("test_indices", data=test_idx)

        # Metadata
        f.attrs["n_samples"] = genotypes.shape[0]
        f.attrs["n_snps"] = genotypes.shape[1]
        f.attrs["phenotype_mean"] = metadata["phenotype_mean"]
        f.attrs["phenotype_std"] = metadata["phenotype_std"]

    print(f"Saved processed data to: {output_path}")


def main():
    args = parse_args()

    print("=" * 60)
    print("HMamba-GxE Data Preprocessing")
    print("=" * 60)

    # Load data
    print(f"\nLoading data from: {args.input}")
    genotypes, phenotypes, environments, accession_ids = load_data(args.input)
    print(f"  Loaded {genotypes.shape[0]} samples with {genotypes.shape[1]} SNPs")

    # Select SNPs
    print(f"\nSelecting {args.n_snps} SNPs...")
    genotypes, snp_indices = select_snps(genotypes, args.n_snps)
    print(f"  Selected SNPs shape: {genotypes.shape}")

    # Encode environment
    print("\nEncoding environment values...")
    environments = encode_environment(environments)

    # Normalize phenotypes
    print("\nNormalizing phenotypes...")
    phenotypes, pheno_mean, pheno_std = normalize_phenotypes(phenotypes)
    print(f"  Mean: {pheno_mean:.4f}, Std: {pheno_std:.4f}")

    # Create splits
    print(f"\nCreating data splits (train={args.train_ratio}, val={args.val_ratio})...")
    train_idx, val_idx, test_idx = create_splits(
        genotypes.shape[0], args.train_ratio, args.val_ratio, args.seed
    )
    print(f"  Train: {len(train_idx)}, Val: {len(val_idx)}, Test: {len(test_idx)}")

    # Save processed data
    metadata = {
        "phenotype_mean": float(pheno_mean),
        "phenotype_std": float(pheno_std),
        "snp_indices": snp_indices.tolist(),
        "n_snps": args.n_snps
    }
    save_processed_data(
        args.output, genotypes, phenotypes, environments,
        train_idx, val_idx, test_idx, metadata
    )

    print("\n" + "=" * 60)
    print("Preprocessing complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
