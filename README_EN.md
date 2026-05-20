# Internal Threat Behavior SPC Baseline Detection System

Using Statistical Process Control (SPC) instead of LLM to establish multi-dimensional baselines for hospital internal user behavior, detecting insider threat signals such as after-hours access, unfamiliar departments, and privilege escalation, outputting CLI alert reports and department risk rankings.

Designed for equal-level protection compliance and information security operations.

## Core Features

- **LLM-Free Design**: Uses EWMA Statistical Process Control with zero hallucination risk
- **Multi-Dimensional Baseline**: Access frequency, circadian deviation, department dispersion, privilege utilization rate
- **Real-Time Detection**: Supports incremental updates and real-time alerts
- **Colorful CLI**: Rich table output, high-risk users at a glance
- **Department Ranking**: Multi-dimensional department risk comparison

## Technical Architecture

- **Python Core Engine**: EWMA baseline modeling, feature extraction, anomaly scoring
- **TypeScript CLI**: Commander.js command-line tool, chalk colored output

## Quick Start

```bash
# Install Python dependencies
pip install -e .

# Generate simulated data
python -m src.data.simulator

# Run detection
spc-detect detect --data-dir ./data

# View help
spc-detect --help
```

## Directory Structure

```
internal-threat-spc/
├── src/
│   ├── core/          # Core engine (feature extraction, EWMA, anomaly scoring)
│   ├── models/        # Data models
│   ├── utils/         # Utility functions
│   └── data/          # Data loading and simulation
├── cli/               # TypeScript CLI
│   └── src/
└── data/              # Data directory
```

## Output Example

After detection completes, outputs:
- High-risk user table (sorted by anomaly score)
- Department risk ranking
- Anomaly trend summary

---

## Support the Author

If you find this project helpful, feel free to buy me a coffee! ☕

![Buy Me a Coffee](buymeacoffee.png)

**Buy me a coffee (crypto)**

| Chain | Address |
|-------|---------|
| BTC | `bc1qc0f5tv577z7yt59tw8sqaq3tey98xehy32frzd` |
| ETH / USDT | `0x3b7b6c47491e4778157f0756102f134d05070704` |
| SOL | `6Xuk373zc6x6XWcAAuqvbWW92zabJdCmN3CSwpsVM6sd` |
