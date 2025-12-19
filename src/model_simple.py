"""
Simplified and Robust Model for HMamba-GxE
Focus on reliability and performance over complexity
"""

import torch
import torch.nn as nn
import torch.nn.functional as F
from typing import Tuple, Optional


class SimpleMambaBlock(nn.Module):
    """Simplified Mamba-style block with proven architecture"""
    
    def __init__(self, d_model: int, expand: int = 2, dropout: float = 0.25):
        super().__init__()
        d_inner = d_model * expand
        
        # Input projection
        self.proj_in = nn.Linear(d_model, d_inner * 2)
        
        # Depthwise convolution for local patterns
        self.conv = nn.Conv1d(d_inner, d_inner, kernel_size=3, padding=1, groups=d_inner)
        
        # Output projection
        self.proj_out = nn.Linear(d_inner, d_model)
        
        self.dropout = nn.Dropout(dropout)
        self.norm = nn.LayerNorm(d_model)
        
    def forward(self, x: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: (batch, seq_len, d_model) or (batch, d_model)
        """
        # Handle both 2D and 3D inputs
        input_2d = x.dim() == 2
        if input_2d:
            x = x.unsqueeze(1)  # (batch, 1, d_model)
        
        residual = x
        x = self.norm(x)
        
        # Project and split
        x = self.proj_in(x)
        x_main, x_gate = x.chunk(2, dim=-1)
        
        # Conv for sequence modeling
        batch, seq_len, d = x_main.shape
        x_main = x_main.transpose(1, 2)  # (batch, d, seq_len)
        x_main = self.conv(x_main)
        x_main = x_main.transpose(1, 2)  # (batch, seq_len, d)
        
        # Gating
        x = x_main * F.silu(x_gate)
        
        # Project back
        x = self.proj_out(x)
        x = self.dropout(x)
        
        # Residual
        x = x + residual
        
        if input_2d:
            x = x.squeeze(1)
        
        return x


class EnvironmentEncoder(nn.Module):
    """Encode environment to conditioning vector"""
    
    def __init__(self, d_model: int):
        super().__init__()
        self.net = nn.Sequential(
            nn.Linear(1, d_model),
            nn.SiLU(),
            nn.Linear(d_model, d_model * 2),  # For scale and shift
        )
    
    def forward(self, env: torch.Tensor) -> Tuple[torch.Tensor, torch.Tensor]:
        """
        Args:
            env: (batch, 1)
        Returns:
            scale, shift: each (batch, d_model)
        """
        out = self.net(env)
        scale, shift = out.chunk(2, dim=-1)
        return scale, shift


class GenotypeEncoder(nn.Module):
    """Encode genotype with environment conditioning"""
    
    def __init__(self, seq_length: int, d_model: int, n_layers: int, dropout: float = 0.25):
        super().__init__()
        
        # SNP embedding
        self.embedding = nn.Linear(seq_length, d_model)
        
        # Positional encoding
        self.pos_encoding = nn.Parameter(torch.randn(1, 1, d_model) * 0.02)
        
        # Mamba blocks
        self.blocks = nn.ModuleList([
            SimpleMambaBlock(d_model, expand=2, dropout=dropout)
            for _ in range(n_layers)
        ])
        
        self.norm = nn.LayerNorm(d_model)
        
    def forward(self, x: torch.Tensor, env_scale: torch.Tensor, env_shift: torch.Tensor) -> torch.Tensor:
        """
        Args:
            x: (batch, seq_length) genotype
            env_scale: (batch, d_model)
            env_shift: (batch, d_model)
        """
        # Embed
        x = self.embedding(x)  # (batch, d_model)
        x = x.unsqueeze(1)  # (batch, 1, d_model)
        
        # Add positional encoding
        x = x + self.pos_encoding
        
        # Apply conditioning and blocks
        for block in self.blocks:
            # Environment conditioning (AdaLN style)
            x_norm = self.norm(x)
            x_cond = x_norm * (1 + env_scale.unsqueeze(1)) + env_shift.unsqueeze(1)
            x = block(x_cond) + x  # Residual
        
        # Global pooling
        x = x.mean(dim=1)  # (batch, d_model)
        
        return x


class SimpleHMambaGxE(nn.Module):
    """
    Simplified HMamba-GxE Model

    Architecture:
    1. Environment encoder
    2. Genotype encoder with environment conditioning
    3. Prediction head
    """
    
    def __init__(
        self,
        seq_length: int = 5000,
        d_model: int = 96,
        n_layers: int = 4,
        dropout: float = 0.25
    ):
        super().__init__()

        self.seq_length = seq_length
        self.d_model = d_model
        
        # Environment encoder
        self.env_encoder = EnvironmentEncoder(d_model)
        
        # Genotype encoder
        self.genotype_encoder = GenotypeEncoder(seq_length, d_model, n_layers, dropout)
        
        # Prediction head
        self.head = nn.Sequential(
            nn.Linear(d_model, d_model // 2),
            nn.SiLU(),
            nn.Dropout(dropout),
            nn.Linear(d_model // 2, 1)
        )
    
    def forward(self, genotype: torch.Tensor, environment: torch.Tensor) -> torch.Tensor:
        """
        Args:
            genotype: (batch, seq_length)
            environment: (batch, 1)
        Returns:
            prediction: (batch, 1)
        """
        # Encode environment
        env_scale, env_shift = self.env_encoder(environment)
        
        # Encode genotype with environment conditioning
        features = self.genotype_encoder(genotype, env_scale, env_shift)
        
        # Predict
        output = self.head(features)
        
        return output


class BaselineMLP(nn.Module):
    """Simple MLP baseline for comparison"""
    
    def __init__(self, seq_length: int = 5000, hidden_dims: list = [256, 128, 64]):
        super().__init__()
        
        layers = []
        in_dim = seq_length + 1  # Genotype + environment
        
        for hidden_dim in hidden_dims:
            layers.extend([
                nn.Linear(in_dim, hidden_dim),
                nn.BatchNorm1d(hidden_dim),
                nn.ReLU(),
                nn.Dropout(0.2)
            ])
            in_dim = hidden_dim
        
        layers.append(nn.Linear(in_dim, 1))
        self.net = nn.Sequential(*layers)
    
    def forward(self, genotype: torch.Tensor, environment: torch.Tensor) -> torch.Tensor:
        x = torch.cat([genotype, environment], dim=-1)
        return self.net(x)


def build_model(
    model_type: str = 'hyper_mamba',
    seq_length: int = 5000,
    d_model: int = 96,
    n_layers: int = 4,
    dropout: float = 0.25
) -> nn.Module:
    """Factory function to build models"""
    
    if model_type == 'hyper_mamba':
        model = SimpleHMambaGxE(
            seq_length=seq_length,
            d_model=d_model,
            n_layers=n_layers,
            dropout=dropout
        )
    elif model_type == 'baseline':
        model = BaselineMLP(seq_length=seq_length)
    else:
        raise ValueError(f"Unknown model type: {model_type}")
    
    # Count parameters
    n_params = sum(p.numel() for p in model.parameters() if p.requires_grad)
    print(f"✓ Built {model_type} with {n_params:,} parameters")
    
    return model


if __name__ == "__main__":
    # Test the model
    batch_size = 16
    seq_length = 5000

    model = build_model('hyper_mamba', seq_length=seq_length, d_model=64, n_layers=2)
    
    genotype = torch.randn(batch_size, seq_length)
    environment = torch.randn(batch_size, 1)
    
    output = model(genotype, environment)
    print(f"Output shape: {output.shape}")
    assert output.shape == (batch_size, 1), "Output shape mismatch"
    print("✓ Model test passed!")
