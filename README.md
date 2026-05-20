# 内部威胁行为SPC基线检测系统

用统计过程控制（SPC）替代LLM，对医院内部用户行为建立多维基线，检测非工作时间/陌生科室/越权访问等内鬼信号，输出CLI告警报告和科室风险排名。

面向等保合规和信息科安全运维。

## 核心特性

- **无LLM设计**：采用EWMA统计过程控制，零幻觉风险
- **多维基线**：访问频率、作息偏离度、科室分散度、权限使用率
- **实时检测**：支持增量更新和实时告警
- **彩色CLI**：Rich表格输出，高危用户一目了然
- **科室排名**：多维度科室风险对比

## 技术架构

- **Python核心引擎**：EWMA基线建模、特征提取、异常积分
- **TypeScript CLI**：Commander.js命令行工具，chalk彩色输出

## 快速开始

```bash
# Python依赖安装
pip install -e .

# 生成模拟数据
python -m src.data.simulator

# 运行检测
spc-detect detect --data-dir ./data

# 查看帮助
spc-detect --help
```

## 目录结构

```
internal-threat-spc/
├── src/
│   ├── core/          # 核心引擎（特征提取、EWMA、异常积分）
│   ├── models/        # 数据模型
│   ├── utils/         # 工具函数
│   └── data/          # 数据加载与模拟
├── cli/               # TypeScript CLI
│   └── src/
└── data/              # 数据目录
```

## 输出示例

检测完成后输出：
- 高危用户表格（按异常分数排序）
- 科室风险排名
- 异常趋势摘要

---

## 支持作者

如果您觉得这个项目对您有帮助，欢迎打赏支持！
Wechat:gdgdmp
![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| 币种 | 地址 |
|------|------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAUqvbWW92zabJdCmN3CSwpsVM6sd` |