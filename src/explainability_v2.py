"""
GxE交互可解释性分析模块
通过显著性分析识别环境特异性的重要SNP
"""

import torch
import torch.nn as nn
import numpy as np
from typing import Dict, Tuple, List


class GxEInteractionAnalyzer:
    """
    分析基因型-环境交互
    识别在不同环境下重要性不同的SNP
    """
    
    def __init__(self, model: nn.Module, device: str = 'cuda'):
        self.model = model
        self.device = device
        self.model.eval()
    
    def compute_saliency(
        self, 
        genotype: torch.Tensor, 
        environment: torch.Tensor
    ) -> np.ndarray:
        """
        计算每个SNP对预测的贡献度（梯度显著性）
        
        Args:
            genotype: (batch, n_snps) 基因型
            environment: (batch, 1) 环境
            
        Returns:
            saliency: (n_snps,) 每个SNP的重要性分数
        """
        genotype = genotype.to(self.device)
        environment = environment.to(self.device)
        
        # 需要计算梯度
        genotype.requires_grad = True
        
        # 前向传播
        output = self.model(genotype, environment)
        
        # 反向传播计算梯度
        output.backward(torch.ones_like(output))
        
        # 显著性 = 梯度绝对值
        saliency = genotype.grad.abs().squeeze(0).cpu().numpy()
        
        return saliency
    
    def compare_environment_saliency(
        self,
        genotype: torch.Tensor,
        env1_value: float,
        env2_value: float,
        n_top_snps: int = 50
    ) -> Dict:
        """
        比较同一基因型在两个环境下的SNP重要性
        
        Args:
            genotype: (1, n_snps) 单个基因型
            env1_value: 环境1的值
            env2_value: 环境2的值
            n_top_snps: 展示top-K个SNP
            
        Returns:
            结果字典包含显著性、相似度等信息
        """
        # 创建环境张量
        env1 = torch.FloatTensor([[env1_value]])
        env2 = torch.FloatTensor([[env2_value]])
        
        # 计算两个环境下的显著性
        saliency_env1 = self.compute_saliency(genotype.clone(), env1)
        saliency_env2 = self.compute_saliency(genotype.clone(), env2)
        
        # Top-K SNP
        top_indices_env1 = np.argsort(saliency_env1)[-n_top_snps:][::-1]
        top_indices_env2 = np.argsort(saliency_env2)[-n_top_snps:][::-1]
        
        # Jaccard相似度（衡量GxE强度）
        set1 = set(top_indices_env1)
        set2 = set(top_indices_env2)
        jaccard = len(set1 & set2) / len(set1 | set2)
        
        # 相关性
        correlation = np.corrcoef(saliency_env1, saliency_env2)[0, 1]
        
        # 环境特异性SNP
        env1_specific = set1 - set2  # 只在环境1重要
        env2_specific = set2 - set1  # 只在环境2重要
        
        # 解释
        if jaccard < 0.3:
            interpretation = "STRONG GxE: SNP重要性高度依赖环境"
        elif jaccard < 0.6:
            interpretation = "MODERATE GxE: 存在明显的环境特异性"
        else:
            interpretation = "WEAK GxE: SNP重要性较为稳定"
        
        return {
            'saliency_env1': saliency_env1.tolist(),
            'saliency_env2': saliency_env2.tolist(),
            'top_snps_env1': top_indices_env1.tolist(),
            'top_snps_env2': top_indices_env2.tolist(),
            'env1_specific_snps': list(env1_specific),
            'env2_specific_snps': list(env2_specific),
            'jaccard': float(jaccard),
            'correlation': float(correlation),
            'interpretation': interpretation,
            'env1_value': env1_value,
            'env2_value': env2_value
        }
    
    def analyze_gxe_strength(
        self,
        genotypes: torch.Tensor,
        env_values: List[float],
        n_samples: int = 100
    ) -> Dict:
        """
        分析数据集整体的GxE交互强度
        
        Args:
            genotypes: (n, n_snps) 多个基因型
            env_values: 环境值列表
            n_samples: 采样数量
            
        Returns:
            整体GxE分析结果
        """
        n_total = len(genotypes)
        sample_indices = np.random.choice(n_total, min(n_samples, n_total), replace=False)
        
        jaccard_scores = []
        
        for idx in sample_indices:
            genotype = genotypes[idx:idx+1]
            
            # 比较所有环境对
            for i in range(len(env_values)):
                for j in range(i+1, len(env_values)):
                    result = self.compare_environment_saliency(
                        genotype, env_values[i], env_values[j], n_top_snps=30
                    )
                    jaccard_scores.append(result['jaccard'])
        
        mean_jaccard = np.mean(jaccard_scores)
        
        if mean_jaccard < 0.3:
            overall_interpretation = "数据集显示STRONG GxE交互"
        elif mean_jaccard < 0.6:
            overall_interpretation = "数据集显示MODERATE GxE交互"
        else:
            overall_interpretation = "数据集显示WEAK GxE交互"
        
        return {
            'mean_jaccard': float(mean_jaccard),
            'std_jaccard': float(np.std(jaccard_scores)),
            'min_jaccard': float(np.min(jaccard_scores)),
            'max_jaccard': float(np.max(jaccard_scores)),
            'interpretation': overall_interpretation,
            'n_comparisons': len(jaccard_scores)
        }
    
    def identify_key_snps(
        self,
        genotypes: torch.Tensor,
        environments: torch.Tensor,
        n_top: int = 20
    ) -> Dict:
        """
        识别数据集中最重要的SNP
        
        Args:
            genotypes: (n, n_snps)
            environments: (n, 1)
            n_top: 返回top-K
            
        Returns:
            关键SNP及其重要性
        """
        all_saliency = []
        
        n_samples = min(len(genotypes), 200)  # 采样避免太慢
        indices = np.random.choice(len(genotypes), n_samples, replace=False)
        
        for idx in indices:
            genotype = genotypes[idx:idx+1]
            environment = environments[idx:idx+1]
            
            saliency = self.compute_saliency(genotype, environment)
            all_saliency.append(saliency)
        
        # 平均显著性
        mean_saliency = np.mean(all_saliency, axis=0)
        std_saliency = np.std(all_saliency, axis=0)
        
        # Top SNP
        top_indices = np.argsort(mean_saliency)[-n_top:][::-1]
        
        return {
            'top_snp_indices': top_indices.tolist(),
            'top_snp_scores': mean_saliency[top_indices].tolist(),
            'top_snp_std': std_saliency[top_indices].tolist(),
            'mean_saliency_all': mean_saliency.tolist(),
            'n_samples_analyzed': n_samples
        }


def visualize_gxe_comparison(result: Dict, save_path: str = None):
    """
    可视化GxE比较结果
    
    Args:
        result: compare_environment_saliency的返回结果
        save_path: 保存路径
    """
    try:
        import matplotlib.pyplot as plt
        
        fig, axes = plt.subplots(1, 2, figsize=(14, 5))
        
        # 左图：Top SNP对比
        top_env1 = result['top_snps_env1'][:20]
        top_env2 = result['top_snps_env2'][:20]
        
        saliency_env1 = np.array(result['saliency_env1'])
        saliency_env2 = np.array(result['saliency_env2'])
        
        axes[0].scatter(saliency_env1[top_env1], saliency_env2[top_env1], 
                       alpha=0.6, s=80, label=f'Env1 Top SNPs')
        axes[0].scatter(saliency_env1[top_env2], saliency_env2[top_env2], 
                       alpha=0.6, s=80, label=f'Env2 Top SNPs')
        
        # 对角线
        max_val = max(saliency_env1.max(), saliency_env2.max())
        axes[0].plot([0, max_val], [0, max_val], 'k--', alpha=0.3)
        
        axes[0].set_xlabel(f'Saliency in Env1 ({result["env1_value"]})')
        axes[0].set_ylabel(f'Saliency in Env2 ({result["env2_value"]})')
        axes[0].set_title('SNP Importance Comparison')
        axes[0].legend()
        axes[0].grid(alpha=0.3)
        
        # 右图：Jaccard和相关性
        metrics = ['Jaccard\nSimilarity', 'Pearson\nCorrelation']
        values = [result['jaccard'], result['correlation']]
        colors = ['skyblue', 'lightcoral']
        
        bars = axes[1].bar(metrics, values, color=colors, alpha=0.7, edgecolor='black')
        axes[1].set_ylim(0, 1)
        axes[1].set_ylabel('Score')
        axes[1].set_title('GxE Interaction Metrics')
        axes[1].grid(axis='y', alpha=0.3)
        
        # 添加数值标签
        for bar, val in zip(bars, values):
            height = bar.get_height()
            axes[1].text(bar.get_x() + bar.get_width()/2., height,
                        f'{val:.3f}', ha='center', va='bottom', fontsize=12, fontweight='bold')
        
        # 添加解释
        fig.suptitle(f'GxE Analysis: {result["interpretation"]}', 
                    fontsize=14, fontweight='bold', y=1.02)
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"✓ GxE可视化已保存到: {save_path}")
        else:
            plt.show()
        
        plt.close()
        
    except ImportError:
        print("⚠️  matplotlib未安装，跳过可视化")


if __name__ == "__main__":
    # 测试代码
    print("GxE交互分析模块已加载")
