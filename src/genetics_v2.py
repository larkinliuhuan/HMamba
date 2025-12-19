"""
基因型逆向设计模块
使用遗传算法设计最优基因型
"""

import torch
import torch.nn as nn
import numpy as np
from typing import Dict, Optional, Tuple
from tqdm import tqdm


class EvolutionaryDesigner:
    """
    使用遗传算法设计最优基因型
    目标：针对特定环境，设计表型最优的基因型
    """
    
    def __init__(
        self,
        model: nn.Module,
        population_size: int = 200,
        n_snps: int = 1000,
        mutation_rate: float = 0.01,
        crossover_rate: float = 0.7,
        elite_rate: float = 0.1,
        device: str = 'cuda'
    ):
        """
        Args:
            model: 训练好的预测模型
            population_size: 种群大小
            n_snps: SNP数量
            mutation_rate: 突变率
            crossover_rate: 交叉率
            elite_rate: 精英保留比例
            device: 计算设备
        """
        self.model = model
        self.model.eval()
        self.device = device
        
        self.population_size = population_size
        self.n_snps = n_snps
        self.mutation_rate = mutation_rate
        self.crossover_rate = crossover_rate
        self.n_elite = int(population_size * elite_rate)
        
        # 初始化种群
        self.population = None
        self.fitness_history = []
        self.diversity_history = []
    
    def initialize_population(
        self, 
        real_genotypes: Optional[np.ndarray] = None,
        warm_start: bool = True
    ):
        """
        初始化种群
        
        Args:
            real_genotypes: 真实基因型数据（用于warm start）
            warm_start: 是否从真实数据初始化
        """
        if warm_start and real_genotypes is not None:
            # Warm start: 从真实数据中采样 + 随机扰动
            n_real = len(real_genotypes)
            indices = np.random.choice(n_real, self.population_size, replace=True)
            
            self.population = real_genotypes[indices].copy()
            
            # 随机扰动一部分
            n_perturb = self.population_size // 2
            for i in range(n_perturb):
                n_mutations = np.random.randint(1, max(2, self.n_snps // 20))
                mutation_indices = np.random.choice(self.n_snps, n_mutations, replace=False)
                self.population[i, mutation_indices] = 1 - self.population[i, mutation_indices]
        else:
            # 完全随机初始化
            self.population = np.random.randint(0, 2, (self.population_size, self.n_snps)).astype(np.float32)
    
    def evaluate_fitness(
        self, 
        population: np.ndarray,
        target_env: float,
        maximize: bool = True
    ) -> np.ndarray:
        """
        评估种群的适应度
        
        Args:
            population: (population_size, n_snps)
            target_env: 目标环境值
            maximize: True则最大化表型，False则最小化
            
        Returns:
            fitness: (population_size,) 适应度分数
        """
        with torch.no_grad():
            genotypes = torch.FloatTensor(population).to(self.device)
            environments = torch.FloatTensor([[target_env]] * len(population)).to(self.device)
            
            predictions = self.model(genotypes, environments).cpu().numpy().squeeze()
        
        if not maximize:
            predictions = -predictions
        
        return predictions
    
    def selection(self, fitness: np.ndarray) -> np.ndarray:
        """
        锦标赛选择
        
        Args:
            fitness: (population_size,) 适应度
            
        Returns:
            selected_indices: 被选中的个体索引
        """
        n_select = self.population_size - self.n_elite
        selected_indices = []
        
        for _ in range(n_select):
            # 锦标赛大小=3
            tournament = np.random.choice(self.population_size, 3, replace=False)
            winner = tournament[np.argmax(fitness[tournament])]
            selected_indices.append(winner)
        
        return np.array(selected_indices)
    
    def crossover(self, parent1: np.ndarray, parent2: np.ndarray) -> Tuple[np.ndarray, np.ndarray]:
        """
        单点交叉
        
        Args:
            parent1, parent2: (n_snps,) 父代基因型
            
        Returns:
            offspring1, offspring2: 子代基因型
        """
        if np.random.random() > self.crossover_rate:
            return parent1.copy(), parent2.copy()
        
        crossover_point = np.random.randint(1, self.n_snps)
        
        offspring1 = np.concatenate([parent1[:crossover_point], parent2[crossover_point:]])
        offspring2 = np.concatenate([parent2[:crossover_point], parent1[crossover_point:]])
        
        return offspring1, offspring2
    
    def mutate(self, genotype: np.ndarray) -> np.ndarray:
        """
        随机突变
        
        Args:
            genotype: (n_snps,) 基因型
            
        Returns:
            mutated_genotype: 突变后的基因型
        """
        mutated = genotype.copy()
        mutation_mask = np.random.random(self.n_snps) < self.mutation_rate
        mutated[mutation_mask] = 1 - mutated[mutation_mask]
        
        return mutated
    
    def compute_diversity(self, population: np.ndarray) -> float:
        """
        计算种群多样性（平均汉明距离）
        
        Args:
            population: (population_size, n_snps)
            
        Returns:
            diversity: 多样性分数
        """
        n = len(population)
        if n <= 1:
            return 0.0
        
        # 随机采样计算（避免O(n²)复杂度）
        n_samples = min(100, n)
        indices = np.random.choice(n, n_samples, replace=False)
        sample_pop = population[indices]
        
        distances = []
        for i in range(n_samples):
            for j in range(i+1, n_samples):
                hamming = np.sum(sample_pop[i] != sample_pop[j])
                distances.append(hamming / self.n_snps)
        
        return np.mean(distances) if distances else 0.0
    
    def evolve(
        self,
        target_env: float,
        n_generations: int = 100,
        real_genotypes: Optional[np.ndarray] = None,
        real_environments: Optional[np.ndarray] = None,
        real_phenotypes: Optional[np.ndarray] = None,
        warm_start: bool = True,
        maximize: bool = True,
        verbose: bool = True
    ) -> Dict:
        """
        执行进化过程
        
        Args:
            target_env: 目标环境
            n_generations: 进化代数
            real_genotypes: 真实数据（用于warm start和对比）
            real_environments: 真实环境
            real_phenotypes: 真实表型
            warm_start: 是否从真实数据初始化
            maximize: 最大化还是最小化表型
            verbose: 是否显示进度
            
        Returns:
            进化历史和统计信息
        """
        # 初始化
        self.initialize_population(real_genotypes, warm_start)
        
        # 计算真实数据的基准
        baseline_fitness = None
        if real_genotypes is not None and real_environments is not None:
            # 找到目标环境下的真实表型
            env_mask = np.abs(real_environments - target_env) < 0.1
            if env_mask.sum() > 0:
                if real_phenotypes is not None:
                    baseline_fitness = real_phenotypes[env_mask].mean()
                else:
                    # 用模型预测
                    baseline_fitness = self.evaluate_fitness(
                        real_genotypes[env_mask][:100], 
                        target_env, 
                        maximize
                    ).mean()
        
        # 进化循环
        best_fitness_history = []
        mean_fitness_history = []
        diversity_history = []
        
        iterator = tqdm(range(n_generations), desc="🧬 进化中") if verbose else range(n_generations)
        
        for gen in iterator:
            # 评估适应度
            fitness = self.evaluate_fitness(self.population, target_env, maximize)
            
            # 记录统计信息
            best_fitness = fitness.max()
            mean_fitness = fitness.mean()
            diversity = self.compute_diversity(self.population)
            
            best_fitness_history.append(best_fitness)
            mean_fitness_history.append(mean_fitness)
            diversity_history.append(diversity)
            
            if verbose and gen % 10 == 0:
                iterator.set_postfix({
                    'best': f'{best_fitness:.2f}',
                    'mean': f'{mean_fitness:.2f}',
                    'div': f'{diversity:.3f}'
                })
            
            # 精英保留
            elite_indices = np.argsort(fitness)[-self.n_elite:]
            elite_population = self.population[elite_indices]
            
            # 选择
            selected_indices = self.selection(fitness)
            selected_population = self.population[selected_indices]
            
            # 交叉和突变
            new_population = []
            for i in range(0, len(selected_population), 2):
                if i + 1 < len(selected_population):
                    parent1 = selected_population[i]
                    parent2 = selected_population[i+1]
                    
                    offspring1, offspring2 = self.crossover(parent1, parent2)
                    offspring1 = self.mutate(offspring1)
                    offspring2 = self.mutate(offspring2)
                    
                    new_population.extend([offspring1, offspring2])
            
            new_population = np.array(new_population[:self.population_size - self.n_elite])
            
            # 组合精英和新个体
            self.population = np.vstack([elite_population, new_population])
        
        # 最终评估
        final_fitness = self.evaluate_fitness(self.population, target_env, maximize)
        best_idx = np.argmax(final_fitness)
        best_genotype = self.population[best_idx]
        best_fitness = final_fitness[best_idx]
        
        # 计算改进
        improvement = 0.0
        if baseline_fitness is not None:
            improvement = ((best_fitness - baseline_fitness) / abs(baseline_fitness)) * 100
        
        # 找到收敛代数
        convergence_gen = n_generations
        for i in range(10, n_generations):
            if np.std(best_fitness_history[i-10:i]) < 0.01:
                convergence_gen = i
                break
        
        return {
            'best_genotype': best_genotype,
            'best_fitness': best_fitness,
            'baseline_fitness': baseline_fitness,
            'improvement_percent': improvement,
            'best_fitness_history': best_fitness_history,
            'mean_fitness_history': mean_fitness_history,
            'diversity_history': diversity_history,
            'convergence_generation': convergence_gen,
            'target_environment': target_env,
            'n_generations': n_generations
        }
    
    def get_best_genotype(self) -> np.ndarray:
        """返回当前最佳基因型"""
        if self.population is None:
            raise ValueError("种群未初始化")
        return self.population[0]  # 假设已排序
    
    def compare_with_real(
        self,
        designed_genotype: np.ndarray,
        real_genotypes: np.ndarray,
        target_env: float
    ) -> Dict:
        """
        比较设计的基因型与真实基因型
        
        Args:
            designed_genotype: 设计的基因型
            real_genotypes: 真实基因型
            target_env: 目标环境
            
        Returns:
            比较结果
        """
        # 评估设计的基因型
        designed_fitness_array = self.evaluate_fitness(
            designed_genotype.reshape(1, -1),
            target_env
        )
        # 安全地获取值（处理0维和1维数组）
        designed_fitness = float(designed_fitness_array.item() if designed_fitness_array.ndim == 0 
                                else designed_fitness_array[0])
        
        # 评估真实基因型
        real_fitness = self.evaluate_fitness(real_genotypes, target_env)
        
        # 统计
        real_mean = real_fitness.mean()
        real_std = real_fitness.std()
        real_max = real_fitness.max()
        percentile = (real_fitness < designed_fitness).mean() * 100
        
        return {
            'designed_fitness': float(designed_fitness),
            'real_mean': float(real_mean),
            'real_std': float(real_std),
            'real_max': float(real_max),
            'percentile': float(percentile),
            'improvement_over_mean': float(designed_fitness - real_mean),
            'improvement_over_max': float(designed_fitness - real_max)
        }


def visualize_evolution(history: Dict, save_path: str = None):
    """
    可视化进化过程
    
    Args:
        history: evolve()的返回结果
        save_path: 保存路径
    """
    try:
        import matplotlib.pyplot as plt
        
        fig, axes = plt.subplots(1, 3, figsize=(16, 4))
        
        generations = range(1, len(history['best_fitness_history']) + 1)
        
        # 1. 适应度曲线
        axes[0].plot(generations, history['best_fitness_history'], 
                    'b-', linewidth=2, label='Best Fitness')
        axes[0].plot(generations, history['mean_fitness_history'], 
                    'g--', linewidth=1.5, alpha=0.7, label='Mean Fitness')
        
        if history['baseline_fitness'] is not None:
            axes[0].axhline(history['baseline_fitness'], color='r', 
                          linestyle=':', linewidth=2, label='Real Data Baseline')
        
        axes[0].set_xlabel('Generation')
        axes[0].set_ylabel('Fitness (Phenotype)')
        axes[0].set_title('Evolution Progress')
        axes[0].legend()
        axes[0].grid(alpha=0.3)
        
        # 2. 多样性曲线
        axes[1].plot(generations, history['diversity_history'], 
                    'purple', linewidth=2)
        axes[1].set_xlabel('Generation')
        axes[1].set_ylabel('Diversity')
        axes[1].set_title('Population Diversity')
        axes[1].grid(alpha=0.3)
        
        # 3. 改进统计
        metrics = ['Baseline', 'Best\nDesigned', 'Improvement\n(%)']
        values = [
            history['baseline_fitness'] if history['baseline_fitness'] else 0,
            history['best_fitness'],
            history['improvement_percent']
        ]
        colors = ['lightblue', 'lightgreen', 'orange']
        
        bars = axes[2].bar(metrics, values, color=colors, alpha=0.7, edgecolor='black')
        axes[2].set_ylabel('Value')
        axes[2].set_title('Performance Summary')
        axes[2].grid(axis='y', alpha=0.3)
        
        # 添加数值标签
        for bar, val in zip(bars, values):
            height = bar.get_height()
            axes[2].text(bar.get_x() + bar.get_width()/2., height,
                        f'{val:.2f}', ha='center', va='bottom', 
                        fontsize=11, fontweight='bold')
        
        plt.tight_layout()
        
        if save_path:
            plt.savefig(save_path, dpi=300, bbox_inches='tight')
            print(f"✓ 进化可视化已保存到: {save_path}")
        else:
            plt.show()
        
        plt.close()
        
    except ImportError:
        print("⚠️  matplotlib未安装，跳过可视化")


if __name__ == "__main__":
    print("基因型逆向设计模块已加载")
