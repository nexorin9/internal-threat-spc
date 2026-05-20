/**
 * single-user 命令 - 查询单个用户的详细异常行为分析
 */

import { Command } from 'commander';
import chalk from 'chalk';
import { PythonBridge } from '../python-bridge';

const bridge = new PythonBridge();

export async function singleUser(userId: string, options: { output?: string }) {
  console.log(chalk.blue(`🔍 查询用户 ${userId} 的详细异常行为...\n`));

  const dataDir = './data';

  try {
    const detectionResult = await bridge.callDetector(dataDir);

    // Extract results array from the detection result object
    const results = (detectionResult as any).results;

    if (!Array.isArray(results)) {
      console.error(chalk.red('❌ 无法解析检测结果'));
      process.exit(1);
    }

    const userResult = results.find((r: any) => r.user_id === userId);

    if (!userResult) {
      console.error(chalk.red(`❌ 未找到用户: ${userId}`));
      process.exit(1);
    }

    console.log(chalk.bold('\n📊 用户异常分析报告'));
    console.log(chalk.gray('─'.repeat(50)));

    const levelColors: Record<string, (text: string) => string> = {
      normal: chalk.green,
      concern: chalk.blue,
      warning: chalk.yellow,
      high_risk: chalk.red
    };

    const color = levelColors[userResult.anomaly_level] || chalk.gray;

    console.log(chalk.bold(`用户ID: ${userResult.user_id}`));
    console.log(`异常等级: ${color(userResult.anomaly_level.toUpperCase())}`);
    console.log(`异常分数: ${color(userResult.anomaly_score.toFixed(2))}`);

    console.log(chalk.gray('\n📈 特征详情:'));
    if (userResult.features) {
      console.log(`  访问频率: ${userResult.features.access_frequency?.toFixed(4) || 'N/A'}`);
      console.log(`  工作时间比例: ${userResult.features.work_hours_ratio?.toFixed(4) || 'N/A'}`);
      console.log(`  科室分散度: ${userResult.features.dept_dispersion?.toFixed(4) || 'N/A'}`);
      console.log(`  权限使用率: ${userResult.features.auth_usage_rate?.toFixed(4) || 'N/A'}`);
    }

    if (userResult.ewma_deviations) {
      console.log(chalk.gray('\n📉 EWMA偏离:'));
      console.log(`  访问频率偏离: ${userResult.ewma_deviations.access_freq_dev?.toFixed(4) || 'N/A'}`);
      console.log(`  工作时间偏离: ${userResult.ewma_deviations.work_hour_dev?.toFixed(4) || 'N/A'}`);
      console.log(`  科室分散偏离: ${userResult.ewma_deviations.dept_disp_dev?.toFixed(4) || 'N/A'}`);
      console.log(`  权限使用偏离: ${userResult.ewma_deviations.privilege_dev?.toFixed(4) || 'N/A'}`);
    }

    console.log(chalk.gray('\n─'.repeat(50)));

    if (options.output) {
      const fs = require('fs');
      fs.writeFileSync(options.output, JSON.stringify(userResult, null, 2));
      console.log(chalk.green(`\n✅ 详细报告已保存到: ${options.output}`));
    }
  } catch (err) {
    console.error(chalk.red('❌ 查询失败:'), err instanceof Error ? err.message : err);
    process.exit(1);
  }
}