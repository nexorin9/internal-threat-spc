/**
 * detect 命令 - 运行异常检测
 */

import { Command } from 'commander';
import chalk from 'chalk';
import { PythonBridge } from '../python-bridge';
import { AnomalyResult } from '../types';

const bridge = new PythonBridge();

export async function detect(options: { output?: string; format?: string; dataDir?: string }) {
  console.log(chalk.blue('🔍 开始异常检测...'));

  const dataDir = options.dataDir || './data';

  try {
    const results = await bridge.callDetector(dataDir, options.output);

    if (Array.isArray(results) && results.length > 0) {
      console.log(chalk.green(`\n✅ 检测完成，发现 ${results.length} 个用户`));

      // 按异常分数排序
      const sorted = [...results].sort((a, b) => b.anomaly_score - a.anomaly_score);

      // 显示高危用户
      const highRisk = sorted.filter(r => r.anomaly_level === 'high_risk');
      const warning = sorted.filter(r => r.anomaly_level === 'warning');
      const concern = sorted.filter(r => r.anomaly_level === 'concern');

      if (highRisk.length > 0) {
        console.log(chalk.red.bold(`\n🚨 高危用户 (${highRisk.length}):`));
        highRisk.forEach(r => {
          console.log(chalk.red(`  - ${r.user_id}: ${r.anomaly_score.toFixed(2)}分`));
        });
      }

      if (warning.length > 0) {
        console.log(chalk.yellow.bold(`\n⚠️ 警告用户 (${warning.length}):`));
        warning.forEach(r => {
          console.log(chalk.yellow(`  - ${r.user_id}: ${r.anomaly_score.toFixed(2)}分`));
        });
      }

      if (concern.length > 0) {
        console.log(chalk.blue.bold(`\n📋 关注用户 (${concern.length}):`));
        concern.forEach(r => {
          console.log(chalk.blue(`  - ${r.user_id}: ${r.anomaly_score.toFixed(2)}分`));
        });
      }

      console.log(chalk.gray('\n详细结果已保存到: ' + (options.output || '标准输出')));
    } else {
      console.log(chalk.yellow('\n📊 未发现异常用户'));
    }
  } catch (err) {
    console.error(chalk.red('❌ 检测失败:'), err instanceof Error ? err.message : err);
    process.exit(1);
  }
}