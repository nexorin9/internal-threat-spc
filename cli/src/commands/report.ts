/**
 * report 命令 - 生成检测报告
 */

import { Command } from 'commander';
import chalk from 'chalk';
import * as fs from 'fs';
import { PythonBridge } from '../python-bridge';

const bridge = new PythonBridge();

export async function report(options: { output?: string; format?: string; dataDir?: string }) {
  console.log(chalk.blue('📄 正在生成检测报告...'));

  const dataDir = options.dataDir || './data';
  const format = options.format || 'json';

  try {
    const output = await bridge.generateReport(dataDir, format as 'json' | 'csv', options.output);

    if (options.output) {
      fs.writeFileSync(options.output, output);
      console.log(chalk.green(`\n✅ 报告已保存到: ${options.output}`));
    } else {
      console.log('\n' + output);
    }
  } catch (err) {
    console.error(chalk.red('❌ 报告生成失败:'), err instanceof Error ? err.message : err);
    process.exit(1);
  }
}