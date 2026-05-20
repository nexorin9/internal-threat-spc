/**
 * TypeScript CLI 主入口 - 内部威胁行为SPC基线检测系统
 */

import { Command } from 'commander';
import { detect } from './commands/detect';
import { report } from './commands/report';
import { baseline } from './commands/baseline';
import { healthCheck } from './commands/health';
import { singleUser } from './commands/single-user';
import { deptRanking } from './commands/dept-ranking';

const program = new Command();

program
  .name('spc-cli')
  .description('内部威胁行为SPC基线检测系统 - CLI工具')
  .version('1.0.0');

program
  .command('detect')
  .description('运行异常检测，对所有用户进行分析')
  .option('-o, --output <path>', '输出文件路径')
  .option('-f, --format <format>', '输出格式 (json|csv|table)', 'table')
  .option('--data-dir <path>', '数据目录路径')
  .action(detect);

program
  .command('report')
  .description('生成检测报告')
  .option('-o, --output <path>', '报告输出路径')
  .option('-f, --format <format>', '报告格式 (json|csv)', 'json')
  .option('--data-dir <path>', '数据目录路径')
  .action(report);

program
  .command('baseline')
  .description('更新EWMA基线')
  .option('--data-dir <path>', '数据目录路径')
  .option('--reset', '重置基线')
  .action(baseline);

program
  .command('health')
  .description('系统健康检查')
  .action(healthCheck);

program
  .command('single-user')
  .argument('<user_id>', '用户ID')
  .description('查询指定用户的详细异常行为')
  .option('-o, --output <path>', '输出文件路径')
  .action(singleUser);

program
  .command('dept-ranking')
  .description('输出各科室的内部威胁风险对比排名')
  .option('-o, --output <path>', '输出文件路径')
  .option('-f, --format <format>', '输出格式 (json|csv|table)', 'table')
  .action(deptRanking);

program.parse(process.argv);