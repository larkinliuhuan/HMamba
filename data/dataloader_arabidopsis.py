"""
拟南芥1001基因组数据加载器
"""

import h5py
import pandas as pd
import numpy as np
import torch
from torch.utils.data import Dataset, DataLoader, random_split
from sklearn.preprocessing import StandardScaler


class ArabidopsisDataset(Dataset):
    """拟南芥数据集"""
    def __init__(self, genotypes, environments, phenotypes):
        self.genotypes = torch.FloatTensor(genotypes)
        self.environments = torch.FloatTensor(environments).unsqueeze(1)
        self.phenotypes = torch.FloatTensor(phenotypes).unsqueeze(1)
    
    def __len__(self):
        return len(self.genotypes)
    
    def __getitem__(self, idx):
        return {
            'genotype': self.genotypes[idx],
            'environment': self.environments[idx],
            'phenotype': self.phenotypes[idx]
        }


def load_arabidopsis_data(data_dir='./data', n_snps=1000, batch_size=32, random_seed=42):
    """
    加载拟南芥1001基因组数据
    
    Args:
        data_dir: 数据目录
        n_snps: 使用的SNP数量（从全部中选择）
        batch_size: 批次大小
        random_seed: 随机种子
    """
    print("="*70)
    print(" 加载拟南芥1001基因组数据")
    print("="*70)
    print()
    
    # 1. 加载SNP数据（HDF5格式）
    print("📊 读取SNP数据...")
    snp_file = f'{data_dir}/1001_SNP_MATRIX/imputed_snps_binary.hdf5'
    
    with h5py.File(snp_file, 'r') as f:
        # 查看数据结构
        print(f"  HDF5 keys: {list(f.keys())}")
        
        # 读取SNP矩阵
        snp_matrix = f['snps'][:]  # (n_snps, n_samples)
        accession_ids = f['accessions'][:] if 'accessions' in f else None
        
        print(f"  原始SNP矩阵: {snp_matrix.shape}")
    
    # 转置为 (n_samples, n_snps)
    snp_matrix = snp_matrix.T
    print(f"  转置后: {snp_matrix.shape}")
    
    # 选择前n_snps个SNP（或随机选择）
    if snp_matrix.shape[1] > n_snps:
        print(f"  从 {snp_matrix.shape[1]} 个SNP中选择 {n_snps} 个...")
        # 随机选择SNP
        np.random.seed(random_seed)
        selected_snps = np.random.choice(snp_matrix.shape[1], n_snps, replace=False)
        selected_snps = np.sort(selected_snps)
        snp_matrix = snp_matrix[:, selected_snps]
        print(f"  选择后: {snp_matrix.shape}")
    
    # 2. 加载表型数据
    print("\n📊 读取表型数据...")
    
    # 读取两个环境的表型
    pheno1 = pd.read_csv(f'{data_dir}/FT10 (10°C 环境).csv')
    pheno2 = pd.read_csv(f'{data_dir}/FT10 (16°C 环境).csv')
    
    print(f"  环境1 (10°C): {len(pheno1)} 样本")
    print(f"  环境2 (16°C): {len(pheno2)} 样本")
    
    # 找到共同样本
    common_ids = set(pheno1['accession_id']) & set(pheno2['accession_id'])
    print(f"  共同样本: {len(common_ids)}")
    
    # 对齐数据
    pheno1 = pheno1[pheno1['accession_id'].isin(common_ids)].sort_values('accession_id')
    pheno2 = pheno2[pheno2['accession_id'].isin(common_ids)].sort_values('accession_id')
    
    # 组合表型矩阵 (n_samples, 2_environments)
    phenotype_matrix = np.column_stack([
        pheno1['phenotype_value'].values,
        pheno2['phenotype_value'].values
    ])
    
    print(f"\n  表型矩阵: {phenotype_matrix.shape}")
    print(f"  表型范围: [{phenotype_matrix.min():.1f}, {phenotype_matrix.max():.1f}]")
    
    # 3. 对齐基因型和表型
    print("\n🔄 对齐基因型和表型...")
    
    # 获取共同的accession IDs
    if accession_ids is not None:
        try:
            accession_ids = [str(aid.decode() if isinstance(aid, bytes) else aid) for aid in accession_ids]
            pheno_ids = set(pheno1['accession_id'].astype(str))
            
            # 找到在两个数据集中都存在的样本
            common_ids_str = pheno_ids & set(accession_ids)
            print(f"  找到共同ID: {len(common_ids_str)}")
            
            # 按ID对齐
            snp_indices = [i for i, aid in enumerate(accession_ids) if aid in common_ids_str]
            pheno_indices = [i for i, pid in enumerate(pheno1['accession_id'].astype(str)) if pid in common_ids_str]
            
            genotypes = snp_matrix[snp_indices]
            phenotypes = phenotype_matrix[pheno_indices]
            
            print(f"  对齐后样本数: {len(genotypes)}")
        except Exception as e:
            print(f"  ⚠️  ID对齐失败: {e}")
            print(f"  使用位置对齐...")
            n_samples = min(len(snp_matrix), len(phenotype_matrix))
            genotypes = snp_matrix[:n_samples]
            phenotypes = phenotype_matrix[:n_samples]
            print(f"  使用前 {n_samples} 个样本")
    else:
        # 简单处理：使用前N个样本
        n_samples = min(len(snp_matrix), len(phenotype_matrix))
        genotypes = snp_matrix[:n_samples]
        phenotypes = phenotype_matrix[:n_samples]
        print(f"  最终样本数: {n_samples}")
    
    # 4. 创建扩展数据（每个基因型在两个环境下）
    print("\n🔄 扩展数据为 基因型×环境 组合...")
    
    n_samples = len(genotypes)  # 获取实际样本数
    n_envs = phenotypes.shape[1]
    
    # 扩展基因型：每个基因型重复n_envs次
    genotypes_expanded = np.repeat(genotypes, n_envs, axis=0)
    
    # 扩展表型：按行展平
    phenotypes_expanded = phenotypes.flatten('C')  # [g1_e1, g1_e2, g2_e1, g2_e2, ...]
    
    # 创建环境标签
    env_values = np.array([0.4, 1.0])  # 10°C=0.4 (冷), 16°C=1.0 (暖)
    environments_expanded = np.tile(env_values, n_samples)
    
    print(f"  扩展后总样本数: {len(genotypes_expanded)}")
    print(f"  基因型形状: {genotypes_expanded.shape}")
    print(f"  环境: {np.unique(environments_expanded)}")
    
    # 5. 标准化表型
    print("\n📊 标准化表型...")
    scaler = StandardScaler()
    phenotypes_expanded = scaler.fit_transform(phenotypes_expanded.reshape(-1, 1)).ravel()
    
    print(f"  标准化后均值: {phenotypes_expanded.mean():.4f}")
    print(f"  标准化后标准差: {phenotypes_expanded.std():.4f}")
    
    # 6. 创建数据集
    print("\n📦 创建PyTorch数据集...")
    
    dataset = ArabidopsisDataset(
        genotypes_expanded,
        environments_expanded,
        phenotypes_expanded
    )
    
    # 划分训练/验证/测试集
    n_total = len(dataset)
    n_train = int(0.7 * n_total)
    n_val = int(0.15 * n_total)
    n_test = n_total - n_train - n_val
    
    train_dataset, val_dataset, test_dataset = random_split(
        dataset, [n_train, n_val, n_test],
        generator=torch.Generator().manual_seed(random_seed)
    )
    
    # 创建DataLoader
    train_loader = DataLoader(train_dataset, batch_size=batch_size, shuffle=True)
    val_loader = DataLoader(val_dataset, batch_size=batch_size, shuffle=False)
    test_loader = DataLoader(test_dataset, batch_size=batch_size, shuffle=False)
    
    print(f"\n✓ 数据加载完成")
    print(f"  训练集: {len(train_dataset)} 样本 ({len(train_loader)} 批次)")
    print(f"  验证集: {len(val_dataset)} 样本 ({len(val_loader)} 批次)")
    print(f"  测试集: {len(test_dataset)} 样本 ({len(test_loader)} 批次)")
    print(f"  SNP数: {genotypes_expanded.shape[1]}")
    print("="*70)
    print()
    
    return train_loader, val_loader, test_loader, scaler


if __name__ == "__main__":
    # 测试数据加载
    train_loader, val_loader, test_loader, scaler = load_arabidopsis_data(
        n_snps=1000,
        batch_size=32
    )
    
    # 查看一个batch
    batch = next(iter(train_loader))
    print("Batch示例:")
    print(f"  genotype: {batch['genotype'].shape}")
    print(f"  environment: {batch['environment'].shape}")
    print(f"  phenotype: {batch['phenotype'].shape}")
