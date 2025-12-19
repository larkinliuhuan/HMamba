#!/usr/bin/env python3
"""
简化版GUI启动器 - 跳过torch依赖检查
适用于查看结果和基本功能
"""

import tkinter as tk
from tkinter import ttk, scrolledtext, messagebox
from pathlib import Path
import json
import os

class SimpleHMambaGUI:
    def __init__(self, root):
        self.root = root
        self.root.title("HMamba AI Crop Design System")
        self.root.geometry("1200x800")
        self.root.configure(bg="#f8fafc")
        
        # 配色方案
        self.COLORS = {
            'primary': '#2563eb',
            'secondary': '#10b981', 
            'accent': '#f59e0b',
            'bg': '#f8fafc',
            'card': '#ffffff',
            'text': '#1e293b'
        }
        
        self.setup_ui()
        
    def setup_ui(self):
        """设置用户界面"""
        # 主标题
        title_frame = tk.Frame(self.root, bg=self.COLORS['primary'], height=80)
        title_frame.pack(fill="x")
        title_frame.pack_propagate(False)
        
        tk.Label(title_frame, 
                text="DNA HMamba - AI Crop Design System", 
                font=("Arial", 20, "bold"),
                fg="white", bg=self.COLORS['primary']).pack(expand=True)
        
        # 创建笔记本（选项卡）
        notebook = ttk.Notebook(self.root)
        notebook.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 创建各个选项卡
        self.create_overview_tab(notebook)
        self.create_results_tab(notebook) 
        self.create_design_tab(notebook)
        
    def create_overview_tab(self, notebook):
        """创建概览选项卡"""
        frame = tk.Frame(notebook, bg=self.COLORS['bg'])
        notebook.add(frame, text="DASH Overview")
        
        # 欢迎信息
        welcome_frame = tk.LabelFrame(frame, text="Welcome", 
                                    font=("Arial", 14, "bold"),
                                    bg=self.COLORS['card'], 
                                    relief="solid", bd=1)
        welcome_frame.pack(fill="x", padx=20, pady=10)
        
        welcome_text = """
        DNA HMamba AI Crop Design System
        
        Features:
        • DNA Model Training & Prediction
        • LAB GxE Analysis  
        • ART Genotype Design
        • CHART Results Visualization
        
        Status: Ready for analysis
        """
        
        tk.Label(welcome_frame, text=welcome_text, 
                font=("Arial", 12), bg=self.COLORS['card'],
                justify="left").pack(padx=20, pady=15)
        
        # 快速统计
        stats_frame = tk.LabelFrame(frame, text="Quick Stats",
                                  font=("Arial", 14, "bold"),
                                  bg=self.COLORS['card'],
                                  relief="solid", bd=1)
        stats_frame.pack(fill="x", padx=20, pady=10)
        
        self.load_quick_stats(stats_frame)
        
    def create_results_tab(self, notebook):
        """创建结果选项卡"""
        frame = tk.Frame(notebook, bg=self.COLORS['bg'])
        notebook.add(frame, text="CHART Results")
        
        # 结果文件列表
        files_frame = tk.LabelFrame(frame, text="Generated Files",
                                  font=("Arial", 14, "bold"), 
                                  bg=self.COLORS['card'],
                                  relief="solid", bd=1)
        files_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        # 创建文件树
        self.create_file_tree(files_frame)
        
        # 操作按钮
        btn_frame = tk.Frame(files_frame, bg=self.COLORS['card'])
        btn_frame.pack(fill="x", padx=10, pady=10)
        
        tk.Button(btn_frame, text="Refresh Files",
                 command=self.refresh_files,
                 bg=self.COLORS['primary'], fg="white",
                 font=("Arial", 12, "bold"),
                 relief="flat", padx=20).pack(side="left", padx=(0, 10))
        
        tk.Button(btn_frame, text="Open Results Folder", 
                 command=self.open_results_folder,
                 bg=self.COLORS['secondary'], fg="white",
                 font=("Arial", 12, "bold"),
                 relief="flat", padx=20).pack(side="left")
    
    def create_design_tab(self, notebook):
        """创建设计选项卡"""
        frame = tk.Frame(notebook, bg=self.COLORS['bg'])
        notebook.add(frame, text="ART Design")
        
        # 设计结果显示
        design_frame = tk.LabelFrame(frame, text="Latest Design Results",
                                   font=("Arial", 14, "bold"),
                                   bg=self.COLORS['card'],
                                   relief="solid", bd=1)
        design_frame.pack(fill="both", expand=True, padx=20, pady=10)
        
        self.load_design_results(design_frame)
        
    def load_quick_stats(self, parent):
        """加载快速统计信息"""
        stats_grid = tk.Frame(parent, bg=self.COLORS['card'])
        stats_grid.pack(fill="x", padx=20, pady=15)
        
        # 统计项目
        stats = [
            ("Total SNPs", "10,709,949", "#2563eb"),
            ("Generated Plots", self.count_files("results", "*.png"), "#10b981"),
            ("Analysis Files", self.count_files("results", "*.txt"), "#f59e0b"),
            ("Model Files", self.count_files("results", "*.json"), "#8b5cf6")
        ]
        
        for i, (label, value, color) in enumerate(stats):
            stat_frame = tk.Frame(stats_grid, bg=color, relief="raised", bd=2)
            stat_frame.grid(row=0, column=i, padx=10, pady=5, ipadx=20, ipady=10)
            
            tk.Label(stat_frame, text=str(value), 
                    font=("Arial", 18, "bold"),
                    fg="white", bg=color).pack()
            
            tk.Label(stat_frame, text=label,
                    font=("Arial", 10),
                    fg="white", bg=color).pack()
    
    def count_files(self, directory, pattern):
        """统计文件数量"""
        try:
            path = Path(directory)
            if path.exists():
                return len(list(path.glob(pattern)))
            return 0
        except:
            return 0
    
    def create_file_tree(self, parent):
        """创建文件树视图"""
        tree_frame = tk.Frame(parent, bg=self.COLORS['card'])
        tree_frame.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 创建Treeview
        columns = ("Type", "Size", "Modified")
        self.tree = ttk.Treeview(tree_frame, columns=columns, show="tree headings")
        
        # 设置列标题
        self.tree.heading("#0", text="File Name")
        self.tree.heading("Type", text="Type") 
        self.tree.heading("Size", text="Size")
        self.tree.heading("Modified", text="Modified")
        
        # 设置列宽
        self.tree.column("#0", width=300)
        self.tree.column("Type", width=100)
        self.tree.column("Size", width=100) 
        self.tree.column("Modified", width=150)
        
        # 滚动条
        scrollbar = ttk.Scrollbar(tree_frame, orient="vertical", command=self.tree.yview)
        self.tree.configure(yscrollcommand=scrollbar.set)
        
        self.tree.pack(side="left", fill="both", expand=True)
        scrollbar.pack(side="right", fill="y")
        
        # 加载文件
        self.refresh_files()
    
    def refresh_files(self):
        """刷新文件列表"""
        # 清空现有项目
        for item in self.tree.get_children():
            self.tree.delete(item)
            
        # 添加结果文件
        results_path = Path("results")
        if results_path.exists():
            self.add_files_to_tree("results", results_path, "")
    
    def add_files_to_tree(self, parent_text, path, parent_id):
        """递归添加文件到树视图"""
        try:
            for item in sorted(path.iterdir()):
                if item.name.startswith('.'):
                    continue
                    
                if item.is_file():
                    # 文件信息
                    size = f"{item.stat().st_size:,} bytes"
                    modified = item.stat().st_mtime
                    file_type = item.suffix.upper() or "FILE"
                    
                    self.tree.insert(parent_id, "end", text=item.name,
                                   values=(file_type, size, "Recent"))
                elif item.is_dir() and not item.name.startswith('__'):
                    # 目录
                    dir_id = self.tree.insert(parent_id, "end", text=f"📁 {item.name}",
                                            values=("DIR", "-", "-"))
                    # 递归添加子项目（限制深度）
                    if len(parent_id.split('/')) < 3:
                        self.add_files_to_tree(f"{parent_text}/{item.name}", item, dir_id)
        except PermissionError:
            pass
    
    def load_design_results(self, parent):
        """加载设计结果"""
        text_widget = scrolledtext.ScrolledText(parent, 
                                               font=("Consolas", 11),
                                               bg="#1e293b", fg="#e2e8f0",
                                               height=20)
        text_widget.pack(fill="both", expand=True, padx=10, pady=10)
        
        # 尝试加载设计结果
        try:
            design_file = Path("results/design_results.json")
            if design_file.exists():
                with open(design_file, 'r') as f:
                    data = json.load(f)
                
                text_widget.insert(tk.END, "ART GENOTYPE DESIGN RESULTS\n")
                text_widget.insert(tk.END, "="*50 + "\n\n")
                
                if "best_genotype" in data:
                    genotype = data["best_genotype"][:50]  # 显示前50个位点
                    text_widget.insert(tk.END, f"Best Genotype (first 50 SNPs):\n")
                    text_widget.insert(tk.END, str(genotype) + "\n\n")
                
                if "fitness_history" in data:
                    history = data["fitness_history"]
                    text_widget.insert(tk.END, f"Optimization History:\n")
                    text_widget.insert(tk.END, f"Generations: {len(history)}\n")
                    if history:
                        text_widget.insert(tk.END, f"Best Fitness: {max(history):.4f}\n")
                        text_widget.insert(tk.END, f"Final Fitness: {history[-1]:.4f}\n\n")
                
                text_widget.insert(tk.END, "Design optimization completed successfully!")
                
            else:
                text_widget.insert(tk.END, "No design results found.\n")
                text_widget.insert(tk.END, "Run genotype design first to see results here.")
                
        except Exception as e:
            text_widget.insert(tk.END, f"Error loading design results: {e}")
    
    def open_results_folder(self):
        """打开结果文件夹"""
        try:
            import subprocess
            import platform
            
            results_path = Path("results").resolve()
            
            if platform.system() == "Windows":
                subprocess.run(f'explorer "{results_path}"', shell=True)
            elif platform.system() == "Darwin":  # macOS
                subprocess.run(["open", str(results_path)])
            else:  # Linux
                subprocess.run(["xdg-open", str(results_path)])
                
        except Exception as e:
            messagebox.showerror("Error", f"Cannot open results folder: {e}")

def main():
    """主函数"""
    print("="*50)
    print("SIMPLE HYPER-MAMBA GUI")
    print("Lightweight version - no torch required")
    print("="*50)
    
    root = tk.Tk()
    app = SimpleHMambaGUI(root)
    
    print("GUI launched successfully!")
    print("Features available:")
    print("  - View project overview")
    print("  - Browse generated results")  
    print("  - Check design results")
    
    root.mainloop()

if __name__ == "__main__":
    main()
