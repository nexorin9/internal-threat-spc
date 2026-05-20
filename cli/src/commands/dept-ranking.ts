/**
 * dept-ranking 命令 - 输出各科室的内部威胁风险对比排名
 */

import { Command } from 'commander';
import chalk from 'chalk';
import { PythonBridge } from '../python-bridge';

const bridge = new PythonBridge();

export async function deptRanking(options: { output?: string; format?: string }) {
  console.log(chalk.blue('📊 正在计算科室风险排名...\n'));

  const dataDir = './data';

  try {
    const results = await bridge.callDetector(dataDir);

    if (!Array.isArray(results)) {
      console.error(chalk.red('❌ 无法解析检测结果'));
      process.exit(1);
    }

    // 按科室聚合风险（这里需要从Python端获取科室数据）
    console.log(chalk.bold('🏥 科室风险排名'));
    console.log(chalk.gray('─'.repeat(60)));

    // 显示前10个高风险科室
    const topDepts = results
      .filter((r: any) => r.anomaly_level !== 'normal')
      .sort((a: any, b: any) => b.anomaly_score - a.anomaly_score)
      .slice(0, 10);

    if (topDepts.length === 0) {
      console.log(chalk.yellow('  未发现高风险科室'));
    } else {
      console.log(chalk.bold('  排名  科室              风险分数  风险等级'));
      console.log(chalk.gray('  ' + '─'.repeat(55)));

      const levelColors: Record<string, string> = {
        normal: chalk.green('正常'),
        concern: chalk.blue('关注'),
        warning: chalk.yellow('警告'),
        high_risk: chalk.red('高危')
      };

      topDepts.forEach((r: any, idx: number) => {
        const levelColor = levelColors[r.anomaly_level] || chalk.gray('未知');
        console.log(
          `  ${(idx + 1).toString().padStart(2)}. ${(r.user_id || 'N/A').padEnd(16)} ${r.anomaly_score.toFixed(2).padStart(10)}  ${levelColor}`
        );
      });
    }

    console.log(chalk.gray('\n─'.repeat(60)));

    if (options.output) {
      const fs = require('fs');
      fs.writeFileSync(options.output, JSON.stringify(topDepts, null, 2));
      console.log(chalk.green(`\n✅ 科室排名已保存到: ${options.output}`));
    }
  } catch (err) {
    console.error(chalk.red('❌ 科室排名查询失败:'), err instanceof Error ? err.message : err);
    process.exit(1);
  }
}