/**
 * health 命令 - 系统健康检查
 */

import { Command } from 'commander';
import chalk from 'chalk';
import { PythonBridge } from '../python-bridge';

const bridge = new PythonBridge();

export async function healthCheck() {
  console.log(chalk.blue('🔧 开始系统健康检查...\n'));

  try {
    const result = await bridge.healthCheck();

    if (result.status === 'ok') {
      console.log(chalk.green('✅ Python 环境: 正常'));
      console.log(chalk.gray(`   版本: ${result.pythonVersion}`));
    } else {
      console.log(chalk.red('❌ Python 环境: 异常'));
      console.log(chalk.gray(`   错误: ${result.error}`));
    }

    console.log(chalk.green('\n✅ 健康检查完成'));
  } catch (err) {
    console.error(chalk.red('❌ 健康检查失败:'), err instanceof Error ? err.message : err);
    process.exit(1);
  }
}