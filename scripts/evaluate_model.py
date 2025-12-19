#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
Model Evaluation Script for HMamba-GxE

This script provides comprehensive model evaluation including:
1. Performance metrics (R², RMSE, MAE, Pearson correlation)
2. Environment-specific analysis
3. Prediction visualization
4. Model comparison
"""

import argparse
import sys
import json
from pathlib import Path

import numpy as np
import torch
import matplotlib.pyplot as plt
from sklearn.metrics import r2_score, mean_squared_error, mean_absolute_error
from scipy.stats import pearsonr

# Add project root to path
PROJECT_ROOT = Path(__file__).parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from src.model_simple import SimpleHMambaGxE, build_model


def parse_args():
    parser = argparse.ArgumentParser(description="Evaluate HMamba-GxE model")
    parser.add_argument("--checkpoint", type=str, required=True,
                        help="Path to model checkpoint")
    parser.add_argument("--data", type=str, required=True,
                        help="Path to test data (HDF5)")
    parser.add_argument("--output-dir", type=str, default="results/evaluation",
                        help="Output directory for results")
    parser.add_argument("--device", type=str, default="auto",
                        help="Device (auto, cuda, cpu)")
    parser.add_argument("--batch-size", type=int, default=64,
                        help="Batch size for evaluation")
    return parser.parse_args()


def load_model(checkpoint_path: str, device: str):
    """Load model from checkpoint."""
    checkpoint = torch.load(checkpoint_path, map_location=device)

    # Get model config
    config = checkpoint.get("config", {})
    n_snps = config.get("n_snps", 5000)
    d_model = config.get("d_model", 96)
    n_layers = config.get("n_layers", 4)
    dropout = config.get("dropout", 0.25)

    # Build model
    model = SimpleHMambaGxE(
        seq_length=n_snps,
        d_model=d_model,
        n_layers=n_layers,
        dropout=dropout
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model.to(device)
    model.eval()

    return model, config


def load_test_data(data_path: str):
    """Load test data from HDF5 file."""
    import h5py

    with h5py.File(data_path, "r") as f:
        genotypes = f["genotypes"][:]
        phenotypes = f["phenotypes"][:]
        environments = f["environments"][:]

        if "test_indices" in f:
            test_idx = f["test_indices"][:]
            genotypes = genotypes[test_idx]
            phenotypes = phenotypes[test_idx]
            environments = environments[test_idx]

    return genotypes, phenotypes, environments


def predict(model, genotypes, environments, device, batch_size=64):
    """Run model predictions."""
    model.eval()
    predictions = []

    n_samples = len(genotypes)
    with torch.no_grad():
        for i in range(0, n_samples, batch_size):
            batch_geno = torch.tensor(
                genotypes[i:i+batch_size], dtype=torch.float32
            ).to(device)
            batch_env = torch.tensor(
                environments[i:i+batch_size].reshape(-1, 1), dtype=torch.float32
            ).to(device)

            pred = model(batch_geno, batch_env)
            predictions.append(pred.cpu().numpy())

    return np.concatenate(predictions).flatten()


def compute_metrics(y_true, y_pred):
    """Compute evaluation metrics."""
    r2 = r2_score(y_true, y_pred)
    rmse = np.sqrt(mean_squared_error(y_true, y_pred))
    mae = mean_absolute_error(y_true, y_pred)
    pearson_r, p_value = pearsonr(y_true, y_pred)

    return {
        "r2": float(r2),
        "rmse": float(rmse),
        "mae": float(mae),
        "pearson_r": float(pearson_r),
        "p_value": float(p_value)
    }


def compute_environment_metrics(y_true, y_pred, environments):
    """Compute metrics for each environment separately."""
    unique_envs = np.unique(environments)
    env_metrics = {}

    for env in unique_envs:
        mask = environments == env
        if mask.sum() > 0:
            metrics = compute_metrics(y_true[mask], y_pred[mask])
            env_name = "10C" if env < 0.5 else "16C"
            env_metrics[env_name] = metrics
            env_metrics[env_name]["n_samples"] = int(mask.sum())

    return env_metrics


def plot_predictions(y_true, y_pred, environments, output_path):
    """Create prediction scatter plot."""
    fig, axes = plt.subplots(1, 3, figsize=(15, 5))

    # Overall predictions
    ax = axes[0]
    ax.scatter(y_true, y_pred, alpha=0.5, s=20)
    ax.plot([y_true.min(), y_true.max()], [y_true.min(), y_true.max()],
            'r--', label='Perfect prediction')
    ax.set_xlabel('True Values')
    ax.set_ylabel('Predicted Values')
    ax.set_title('Overall Predictions')
    r2 = r2_score(y_true, y_pred)
    ax.text(0.05, 0.95, f'R² = {r2:.3f}', transform=ax.transAxes,
            verticalalignment='top', fontsize=12)
    ax.legend()

    # Environment-specific
    colors = {'10C': '#1f77b4', '16C': '#ff7f0e'}

    for i, env_val in enumerate([0.4, 1.0]):
        ax = axes[i + 1]
        mask = np.abs(environments - env_val) < 0.1
        env_name = "10°C" if env_val < 0.5 else "16°C"

        if mask.sum() > 0:
            ax.scatter(y_true[mask], y_pred[mask], alpha=0.5, s=20,
                       color=colors["10C" if env_val < 0.5 else "16C"])
            ax.plot([y_true[mask].min(), y_true[mask].max()],
                    [y_true[mask].min(), y_true[mask].max()],
                    'r--', label='Perfect prediction')
            ax.set_xlabel('True Values')
            ax.set_ylabel('Predicted Values')
            ax.set_title(f'Environment: {env_name}')
            r2 = r2_score(y_true[mask], y_pred[mask])
            ax.text(0.05, 0.95, f'R² = {r2:.3f}', transform=ax.transAxes,
                    verticalalignment='top', fontsize=12)

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved prediction plot: {output_path}")


def plot_residuals(y_true, y_pred, output_path):
    """Create residual analysis plot."""
    residuals = y_true - y_pred

    fig, axes = plt.subplots(1, 2, figsize=(12, 5))

    # Residual distribution
    ax = axes[0]
    ax.hist(residuals, bins=30, edgecolor='black', alpha=0.7)
    ax.axvline(0, color='r', linestyle='--', label='Zero')
    ax.set_xlabel('Residual')
    ax.set_ylabel('Frequency')
    ax.set_title('Residual Distribution')
    ax.legend()

    # Residual vs predicted
    ax = axes[1]
    ax.scatter(y_pred, residuals, alpha=0.5, s=20)
    ax.axhline(0, color='r', linestyle='--')
    ax.set_xlabel('Predicted Values')
    ax.set_ylabel('Residuals')
    ax.set_title('Residuals vs Predicted')

    plt.tight_layout()
    plt.savefig(output_path, dpi=150, bbox_inches='tight')
    plt.close()
    print(f"Saved residual plot: {output_path}")


def main():
    args = parse_args()

    print("=" * 60)
    print("HMamba-GxE Model Evaluation")
    print("=" * 60)

    # Setup device
    if args.device == "auto":
        device = "cuda" if torch.cuda.is_available() else "cpu"
    else:
        device = args.device
    print(f"\nDevice: {device}")

    # Load model
    print(f"\nLoading model from: {args.checkpoint}")
    model, config = load_model(args.checkpoint, device)
    print(f"Model config: {config}")

    # Load test data
    print(f"\nLoading test data from: {args.data}")
    genotypes, phenotypes, environments = load_test_data(args.data)
    print(f"Test samples: {len(genotypes)}")

    # Predict
    print("\nRunning predictions...")
    predictions = predict(model, genotypes, environments, device, args.batch_size)

    # Compute metrics
    print("\nComputing metrics...")
    overall_metrics = compute_metrics(phenotypes, predictions)
    env_metrics = compute_environment_metrics(phenotypes, predictions, environments)

    print("\n" + "-" * 40)
    print("Overall Metrics:")
    print(f"  R²: {overall_metrics['r2']:.4f}")
    print(f"  RMSE: {overall_metrics['rmse']:.4f}")
    print(f"  MAE: {overall_metrics['mae']:.4f}")
    print(f"  Pearson r: {overall_metrics['pearson_r']:.4f}")

    print("\nEnvironment-specific Metrics:")
    for env_name, metrics in env_metrics.items():
        print(f"  {env_name}: R²={metrics['r2']:.4f}, RMSE={metrics['rmse']:.4f}")

    # Save results
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results = {
        "overall": overall_metrics,
        "by_environment": env_metrics,
        "config": config,
        "checkpoint": args.checkpoint,
        "data": args.data
    }

    results_path = output_dir / "evaluation_results.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2)
    print(f"\nSaved results: {results_path}")

    # Generate plots
    plot_predictions(phenotypes, predictions, environments,
                     output_dir / "predictions.png")
    plot_residuals(phenotypes, predictions,
                   output_dir / "residuals.png")

    print("\n" + "=" * 60)
    print("Evaluation complete!")
    print("=" * 60)


if __name__ == "__main__":
    main()
