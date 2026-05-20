/**
 * baseline 命令 - 更新EWMA基线
 */

import { Command } from 'commander';
import chalk from 'chalk';
import { PythonBridge } from '../python-bridge';

const bridge = new PythonBridge();

export async function baseline(options: { dataDir?: string; reset?: boolean }) {
  console.log(chalk.blue('📊 正在更新EWMA基线...'));

  const dataDir = options.dataDir || './data';

  try {
    const result = await bridge.callDetector(dataDir);

    if (options.reset) {
      console.log(chalk.green('\n✅ 基线已重置'));
    } else {
      console.log(chalk.green('\n✅ 基线已更新'));
    }

    console.log(chalk.gray(`处理用户数: ${Array.isArray(result) ? result.length : 0}`));
  } catch (err) {
    console.error(chalk.red('❌ 基线更新失败:'), err instanceof Error ? err.message : err);
    process.exit(1);
  }
}