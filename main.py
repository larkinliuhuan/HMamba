#!/usr/bin/env python
# -*- coding: utf-8 -*-
"""
HMamba-GxE: Hyper-Mamba for Genomic Prediction with G×E Interactions

Main entry point for training, evaluation, and genetic optimization.

Usage:
    python main.py train --config configs/default.yaml
    python main.py evaluate --checkpoint checkpoints/best_model.pt
    python main.py optimize --checkpoint checkpoints/best_model.pt --target-env 0.4
    python main.py gui
"""

import argparse
import sys
import os
import json
from pathlib import Path

# Add project root to path
PROJECT_ROOT = Path(__file__).parent
sys.path.insert(0, str(PROJECT_ROOT))


def parse_args():
    """Parse command line arguments."""
    parser = argparse.ArgumentParser(
        description="HMamba-GxE: Genomic Prediction with Mamba Architecture",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
Examples:
  Train a new model:
    python main.py train --config configs/default.yaml

  Evaluate a trained model:
    python main.py evaluate --checkpoint checkpoints/best_model.pt

  Run genetic optimization:
    python main.py optimize --checkpoint checkpoints/best_model.pt --target-env 0.4

  Launch GUI interface:
    python main.py gui
        """
    )

    subparsers = parser.add_subparsers(dest="command", help="Available commands")

    # Train command
    train_parser = subparsers.add_parser("train", help="Train a new model")
    train_parser.add_argument("--config", type=str, default="configs/default.yaml",
                              help="Path to configuration file")
    train_parser.add_argument("--data-path", type=str, default=None,
                              help="Path to data file (overrides config)")
    train_parser.add_argument("--output-dir", type=str, default="results",
                              help="Output directory for results")
    train_parser.add_argument("--device", type=str, default="auto",
                              choices=["auto", "cuda", "cpu"],
                              help="Device to use for training")
    train_parser.add_argument("--seed", type=int, default=42,
                              help="Random seed for reproducibility")

    # Evaluate command
    eval_parser = subparsers.add_parser("evaluate", help="Evaluate a trained model")
    eval_parser.add_argument("--checkpoint", type=str, required=True,
                             help="Path to model checkpoint")
    eval_parser.add_argument("--data-path", type=str, default=None,
                             help="Path to evaluation data")
    eval_parser.add_argument("--output-dir", type=str, default="results/evaluation",
                             help="Output directory for evaluation results")

    # Optimize command
    opt_parser = subparsers.add_parser("optimize", help="Run genetic optimization")
    opt_parser.add_argument("--checkpoint", type=str, required=True,
                            help="Path to model checkpoint")
    opt_parser.add_argument("--target-env", type=float, required=True,
                            help="Target environment value (0.4=10°C, 1.0=16°C)")
    opt_parser.add_argument("--population-size", type=int, default=200,
                            help="GA population size")
    opt_parser.add_argument("--generations", type=int, default=150,
                            help="Number of GA generations")
    opt_parser.add_argument("--output-dir", type=str, default="results/optimization",
                            help="Output directory for optimization results")

    # GUI command
    gui_parser = subparsers.add_parser("gui", help="Launch GUI interface")
    gui_parser.add_argument("--simple", action="store_true",
                            help="Use simple GUI launcher")

    # Info command
    info_parser = subparsers.add_parser("info", help="Show model and project information")

    return parser.parse_args()


def get_device(device_arg: str) -> str:
    """Get the appropriate device."""
    import torch
    if device_arg == "auto":
        return "cuda" if torch.cuda.is_available() else "cpu"
    return device_arg


def load_config(config_path: str) -> dict:
    """Load configuration from YAML or JSON file."""
    config_path = Path(config_path)

    if not config_path.exists():
        print(f"Warning: Config file {config_path} not found, using defaults")
        return get_default_config()

    if config_path.suffix in [".yaml", ".yml"]:
        try:
            import yaml
            with open(config_path, "r", encoding="utf-8") as f:
                return yaml.safe_load(f)
        except ImportError:
            print("Warning: PyYAML not installed, trying JSON format")

    if config_path.suffix == ".json":
        with open(config_path, "r", encoding="utf-8") as f:
            return json.load(f)

    return get_default_config()


def get_default_config() -> dict:
    """Get default configuration matching actual training parameters."""
    return {
        "model": {
            "type": "hyper_mamba",
            "n_snps": 5000,
            "d_model": 96,
            "n_layers": 4,
            "dropout": 0.25
        },
        "training": {
            "batch_size": 32,
            "learning_rate": 5e-4,
            "weight_decay": 0.1,
            "epochs": 200,
            "patience": 15,
            "min_delta": 1e-4
        },
        "data": {
            "train_ratio": 0.7,
            "val_ratio": 0.15,
            "test_ratio": 0.15,
            "seed": 42
        },
        "optimization": {
            "population_size": 200,
            "generations": 150,
            "crossover_rate": 0.7,
            "mutation_rate": 0.01
        }
    }


def cmd_train(args):
    """Execute training command."""
    import torch
    from src.trainer_improved import ImprovedTrainer
    from src.model_simple import build_model
    from data.dataloader_arabidopsis import ArabidopsisGxEDataset

    print("=" * 60)
    print("HMamba-GxE Training")
    print("=" * 60)

    # Load configuration
    config = load_config(args.config)
    device = get_device(args.device)

    print(f"\nDevice: {device}")
    print(f"Config: {args.config}")
    print(f"Output: {args.output_dir}")

    # Set random seed
    torch.manual_seed(args.seed)
    if device == "cuda":
        torch.cuda.manual_seed(args.seed)

    # Build model
    model_config = config["model"]
    model = build_model(
        model_type=model_config.get("type", "hyper_mamba"),
        seq_length=model_config.get("n_snps", 5000),
        d_model=model_config.get("d_model", 96),
        n_layers=model_config.get("n_layers", 4),
        dropout=model_config.get("dropout", 0.25)
    )

    # Initialize trainer
    train_config = config["training"]
    trainer = ImprovedTrainer(
        model=model,
        device=device,
        learning_rate=train_config.get("learning_rate", 5e-4),
        weight_decay=train_config.get("weight_decay", 0.1)
    )

    # Load data
    data_path = args.data_path or config.get("data", {}).get("path")
    if data_path and Path(data_path).exists():
        dataset = ArabidopsisGxEDataset(data_path)
        train_loader, val_loader, test_loader = dataset.get_data_loaders(
            batch_size=train_config.get("batch_size", 32),
            train_ratio=config["data"].get("train_ratio", 0.7),
            val_ratio=config["data"].get("val_ratio", 0.15)
        )

        # Train
        results = trainer.train(
            train_loader=train_loader,
            val_loader=val_loader,
            epochs=train_config.get("epochs", 200),
            patience=train_config.get("patience", 15)
        )

        # Evaluate on test set
        test_metrics = trainer.evaluate(test_loader)
        results["test_metrics"] = test_metrics

        # Save results
        output_dir = Path(args.output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)

        # Save checkpoint
        checkpoint_path = output_dir / "best_model.pt"
        trainer.save_checkpoint(checkpoint_path)
        print(f"\nCheckpoint saved: {checkpoint_path}")

        # Save training results
        results_path = output_dir / "training_results.json"
        with open(results_path, "w") as f:
            json.dump(results, f, indent=2, default=str)
        print(f"Results saved: {results_path}")

        print("\n" + "=" * 60)
        print("Training Complete!")
        print(f"Test R²: {test_metrics['r2']:.4f}")
        print(f"Test RMSE: {test_metrics['rmse']:.4f}")
        print("=" * 60)
    else:
        print("\nError: Data path not specified or file not found.")
        print("Please specify --data-path or set it in the config file.")
        return 1

    return 0


def cmd_evaluate(args):
    """Execute evaluation command."""
    import torch
    from src.model_simple import SimpleHMambaGxE

    print("=" * 60)
    print("HMamba-GxE Evaluation")
    print("=" * 60)

    checkpoint_path = Path(args.checkpoint)
    if not checkpoint_path.exists():
        print(f"Error: Checkpoint not found: {checkpoint_path}")
        return 1

    # Load checkpoint
    checkpoint = torch.load(checkpoint_path, map_location="cpu")

    print(f"\nCheckpoint: {checkpoint_path}")
    if "config" in checkpoint:
        print(f"Model config: {checkpoint['config']}")
    if "metrics" in checkpoint:
        print(f"Training metrics: {checkpoint['metrics']}")

    return 0


def cmd_optimize(args):
    """Execute genetic optimization command."""
    import torch
    from src.genetics_v2 import GeneticOptimizer
    from src.model_simple import SimpleHMambaGxE

    print("=" * 60)
    print("HMamba-GxE Genetic Optimization")
    print("=" * 60)

    checkpoint_path = Path(args.checkpoint)
    if not checkpoint_path.exists():
        print(f"Error: Checkpoint not found: {checkpoint_path}")
        return 1

    print(f"\nCheckpoint: {checkpoint_path}")
    print(f"Target environment: {args.target_env}")
    print(f"Population size: {args.population_size}")
    print(f"Generations: {args.generations}")

    # Load model
    checkpoint = torch.load(checkpoint_path, map_location="cpu")
    model_config = checkpoint.get("config", {})

    model = SimpleHMambaGxE(
        seq_length=model_config.get("n_snps", 5000),
        d_model=model_config.get("d_model", 96),
        n_layers=model_config.get("n_layers", 4),
        dropout=model_config.get("dropout", 0.25)
    )
    model.load_state_dict(checkpoint["model_state_dict"])
    model.eval()

    # Run optimization
    optimizer = GeneticOptimizer(
        model=model,
        population_size=args.population_size,
        generations=args.generations
    )

    results = optimizer.optimize(target_env=args.target_env)

    # Save results
    output_dir = Path(args.output_dir)
    output_dir.mkdir(parents=True, exist_ok=True)

    results_path = output_dir / f"optimization_env{args.target_env}.json"
    with open(results_path, "w") as f:
        json.dump(results, f, indent=2, default=str)

    print(f"\nResults saved: {results_path}")
    print("=" * 60)

    return 0


def cmd_gui(args):
    """Launch GUI interface."""
    print("Launching HMamba-GxE GUI...")

    if args.simple:
        from gui.simple_gui_launcher import main
    else:
        from gui.hyper_mamba_gui import main

    main()
    return 0


def cmd_info(args):
    """Show project information."""
    print("=" * 60)
    print("HMamba-GxE: Hyper-Mamba for Genomic Prediction")
    print("=" * 60)
    print()
    print("Version: 1.0.0")
    print("Author: [Your Name]")
    print("License: MIT")
    print()
    print("Model Architecture:")
    print("  - State Space Model (Mamba) backbone")
    print("  - Adaptive Layer Normalization (AdaLN) for G×E")
    print("  - Environment-conditioned genomic encoding")
    print()
    print("Default Configuration:")
    config = get_default_config()
    print(f"  - SNPs: {config['model']['n_snps']}")
    print(f"  - Model dimension: {config['model']['d_model']}")
    print(f"  - Layers: {config['model']['n_layers']}")
    print(f"  - Dropout: {config['model']['dropout']}")
    print()
    print("Data Specifications:")
    print("  - Source: 1001 Genomes Project (Arabidopsis)")
    print("  - Environments: 10°C (0.4) and 16°C (1.0)")
    print("  - SNP encoding: Binary (0/1)")
    print("  - Phenotype: Z-score standardized")
    print()
    print("Commands:")
    print("  train    - Train a new model")
    print("  evaluate - Evaluate a trained model")
    print("  optimize - Run genetic optimization")
    print("  gui      - Launch GUI interface")
    print("  info     - Show this information")
    print("=" * 60)
    return 0


def main():
    """Main entry point."""
    args = parse_args()

    if args.command is None:
        print("HMamba-GxE: Genomic Prediction with Mamba Architecture")
        print("Use 'python main.py --help' for usage information")
        print("Use 'python main.py info' for project information")
        return 0

    commands = {
        "train": cmd_train,
        "evaluate": cmd_evaluate,
        "optimize": cmd_optimize,
        "gui": cmd_gui,
        "info": cmd_info
    }

    if args.command in commands:
        return commands[args.command](args)
    else:
        print(f"Unknown command: {args.command}")
        return 1


if __name__ == "__main__":
    sys.exit(main())
