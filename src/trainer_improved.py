"""
Improved Trainer with Better Optimization Strategies
"""

import torch
import torch.nn as nn
from torch.utils.data import DataLoader
from typing import Dict, Optional
from tqdm import tqdm
import numpy as np
import json
import os


class ImprovedTrainer:
    """Trainer with improved optimization and monitoring"""
    
    def __init__(
        self,
        model: nn.Module,
        train_loader: DataLoader,
        val_loader: DataLoader,
        learning_rate: float = 0.001,
        weight_decay: float = 0.01,
        patience: int = 20,
        device: str = 'cuda' if torch.cuda.is_available() else 'cpu'
    ):
        self.model = model.to(device)
        self.train_loader = train_loader
        self.val_loader = val_loader
        self.device = device
        self.patience = patience
        
        # Better optimizer configuration
        self.optimizer = torch.optim.AdamW(
            model.parameters(),
            lr=learning_rate,
            weight_decay=weight_decay,
            betas=(0.9, 0.999)
        )
        
        # Learning rate scheduler with warmup
        self.scheduler = torch.optim.lr_scheduler.OneCycleLR(
            self.optimizer,
            max_lr=learning_rate,
            epochs=100,
            steps_per_epoch=len(train_loader),
            pct_start=0.1,  # 10% warmup
            anneal_strategy='cos'
        )
        
        self.criterion = nn.MSELoss()
        
        # Tracking
        self.history = {
            'train_loss': [],
            'val_loss': [],
            'train_r2': [],
            'val_r2': []
        }
        self.best_val_loss = float('inf')
        self.best_epoch = 0
        self.epochs_without_improvement = 0
        
    def compute_r2(self, y_true: torch.Tensor, y_pred: torch.Tensor) -> float:
        """Compute R² score"""
        ss_res = ((y_true - y_pred) ** 2).sum()
        ss_tot = ((y_true - y_true.mean()) ** 2).sum()
        r2 = 1 - ss_res / (ss_tot + 1e-8)
        return r2.item()
    
    def train_epoch(self) -> Dict[str, float]:
        """Train for one epoch"""
        self.model.train()
        total_loss = 0
        all_preds = []
        all_targets = []
        
        pbar = tqdm(self.train_loader, desc='Training', leave=False)
        for batch in pbar:
            genotype = batch['genotype'].to(self.device)
            environment = batch['environment'].to(self.device)
            phenotype = batch['phenotype'].to(self.device)
            
            # Forward
            self.optimizer.zero_grad()
            pred = self.model(genotype, environment)
            loss = self.criterion(pred, phenotype)
            
            # Backward
            loss.backward()
            torch.nn.utils.clip_grad_norm_(self.model.parameters(), 1.0)
            self.optimizer.step()
            self.scheduler.step()
            
            # Track
            total_loss += loss.item()
            all_preds.append(pred.detach())
            all_targets.append(phenotype.detach())
            
            pbar.set_postfix({'loss': f'{loss.item():.4f}'})
        
        # Compute metrics
        all_preds = torch.cat(all_preds)
        all_targets = torch.cat(all_targets)
        avg_loss = total_loss / len(self.train_loader)
        r2 = self.compute_r2(all_targets, all_preds)
        
        return {'loss': avg_loss, 'r2': r2}
    
    def validate(self) -> Dict[str, float]:
        """Validate the model"""
        self.model.eval()
        total_loss = 0
        all_preds = []
        all_targets = []
        
        with torch.no_grad():
            for batch in self.val_loader:
                genotype = batch['genotype'].to(self.device)
                environment = batch['environment'].to(self.device)
                phenotype = batch['phenotype'].to(self.device)
                
                pred = self.model(genotype, environment)
                loss = self.criterion(pred, phenotype)
                
                total_loss += loss.item()
                all_preds.append(pred)
                all_targets.append(phenotype)
        
        all_preds = torch.cat(all_preds)
        all_targets = torch.cat(all_targets)
        avg_loss = total_loss / len(self.val_loader)
        r2 = self.compute_r2(all_targets, all_preds)
        
        return {'loss': avg_loss, 'r2': r2}
    
    def train(self, n_epochs: int = 100, checkpoint_dir: str = 'checkpoints') -> Dict:
        """Full training loop"""
        os.makedirs(checkpoint_dir, exist_ok=True)
        
        print(f"🚀 Starting training for {n_epochs} epochs...")
        print(f"Device: {self.device}")
        print(f"Model parameters: {sum(p.numel() for p in self.model.parameters()):,}")
        
        for epoch in range(1, n_epochs + 1):
            # Train
            train_metrics = self.train_epoch()
            
            # Validate
            val_metrics = self.validate()
            
            # Record
            self.history['train_loss'].append(train_metrics['loss'])
            self.history['val_loss'].append(val_metrics['loss'])
            self.history['train_r2'].append(train_metrics['r2'])
            self.history['val_r2'].append(val_metrics['r2'])
            
            # Get current LR
            current_lr = self.optimizer.param_groups[0]['lr']
            
            # Print progress
            print(f"Epoch {epoch}/{n_epochs} | "
                  f"Train Loss: {train_metrics['loss']:.4f} | "
                  f"Val Loss: {val_metrics['loss']:.4f} | "
                  f"Train R²: {train_metrics['r2']:.4f} | "
                  f"Val R²: {val_metrics['r2']:.4f} | "
                  f"LR: {current_lr:.6f}")
            
            # Save best model
            if val_metrics['loss'] < self.best_val_loss:
                self.best_val_loss = val_metrics['loss']
                self.best_epoch = epoch
                self.epochs_without_improvement = 0
                
                torch.save({
                    'epoch': epoch,
                    'model_state_dict': self.model.state_dict(),
                    'optimizer_state_dict': self.optimizer.state_dict(),
                    'val_loss': val_metrics['loss'],
                    'val_r2': val_metrics['r2']
                }, os.path.join(checkpoint_dir, 'best_model.pt'))
                print(f"✓ Saved best model (Epoch {epoch})")
            else:
                self.epochs_without_improvement += 1
            
            # Early stopping
            if self.epochs_without_improvement >= self.patience:
                print(f"⏹️  Early stopping triggered at epoch {epoch}")
                break
        
        print(f"✓ Training completed!")
        print(f"✓ Best validation loss: {self.best_val_loss:.4f} at epoch {self.best_epoch}")
        
        # Save history
        with open(os.path.join(checkpoint_dir, 'training_history.json'), 'w') as f:
            json.dump(self.history, f, indent=2)
        
        return self.history
    
    def evaluate(self, test_loader: DataLoader) -> Dict[str, float]:
        """Evaluate on test set"""
        self.model.eval()
        total_loss = 0
        all_preds = []
        all_targets = []
        
        with torch.no_grad():
            for batch in tqdm(test_loader, desc='Testing'):
                genotype = batch['genotype'].to(self.device)
                environment = batch['environment'].to(self.device)
                phenotype = batch['phenotype'].to(self.device)
                
                pred = self.model(genotype, environment)
                loss = self.criterion(pred, phenotype)
                
                total_loss += loss.item()
                all_preds.append(pred)
                all_targets.append(phenotype)
        
        all_preds = torch.cat(all_preds).cpu()
        all_targets = torch.cat(all_targets).cpu()
        
        # Compute metrics
        avg_loss = total_loss / len(test_loader)
        r2 = self.compute_r2(all_targets, all_preds)
        mae = (all_preds - all_targets).abs().mean().item()
        rmse = torch.sqrt(((all_preds - all_targets) ** 2).mean()).item()
        
        metrics = {
            'test_loss': avg_loss,
            'test_r2': r2,
            'test_mae': mae,
            'test_rmse': rmse
        }
        
        # Save metrics
        with open('checkpoints/test_metrics.json', 'w') as f:
            json.dump(metrics, f, indent=2)
        
        return metrics
    
    def load_best_model(self, checkpoint_dir: str = 'checkpoints'):
        """Load the best saved model"""
        checkpoint_path = os.path.join(checkpoint_dir, 'best_model.pt')
        if os.path.exists(checkpoint_path):
            checkpoint = torch.load(checkpoint_path, map_location=self.device)
            self.model.load_state_dict(checkpoint['model_state_dict'])
            print(f"✓ Loaded best model from epoch {checkpoint['epoch']}")
        else:
            print("⚠️ No checkpoint found")
