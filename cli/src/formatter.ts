/**
 * Rich 彩色输出格式化器
 */

import chalk from 'chalk';
import { AnomalyResult, DeptRiskRank } from './types';

/**
 * 异常等级颜色映射
 */
const levelColors: Record<string, chalk.Chalk> = {
  normal: chalk.green,
  concern: chalk.blue,
  warning: chalk.yellow,
  high_risk: chalk.red
};

/**
 * 异常等级标签
 */
const levelLabels: Record<string, string> = {
  normal: '正常',
  concern: '关注',
  warning: '警告',
  high_risk: '高危'
};

/**
 * 输出高危用户表格
 */
export function formatHighRiskTable(results: AnomalyResult[]): string {
  const highRisk = results.filter(r => r.anomaly_level === 'high_risk');

  if (highRisk.length === 0) {
    return chalk.green('✅ 未发现高危用户');
  }

  const lines: string[] = [];
  lines.push(chalk.red.bold('\n🚨 高危用户清单'));
  lines.push(chalk.gray('─'.repeat(70)));
  lines.push(chalk.bold(`  用户ID          异常分数  等级    访问频率  作息偏离  科室分散  权限使用`));
  lines.push(chalk.gray('  ' + '─'.repeat(65)));

  highRisk.forEach(r => {
    const color = levelColors[r.anomaly_level] || chalk.gray;
    lines.push(
      `  ${r.user_id.padEnd(14)} ${r.anomaly_score.toFixed(2).padStart(9)} ${color(levelLabels[r.anomaly_level]).padEnd(8)} ` +
      `${(r.features?.access_frequency || 0).toFixed(2).padStart(8)} ` +
      `${(r.features?.work_hour_deviation || 0).toFixed(2).padStart(8)} ` +
      `${(r.features?.dept_dispersion || 0).toFixed(2).padStart(8)} ` +
      `${(r.features?.privilege_usage || 0).toFixed(2).padStart(8)}`
    );
  });

  lines.push(chalk.gray('─'.repeat(70)));

  return lines.join('\n');
}

/**
 * 输出科室风险排名
 */
export function formatDeptRanking(deptRankings: DeptRiskRank[]): string {
  if (deptRankings.length === 0) {
    return chalk.yellow('📊 暂无科室风险数据');
  }

  const lines: string[] = [];
  lines.push(chalk.bold('\n🏥 科室风险排名'));
  lines.push(chalk.gray('─'.repeat(60)));
  lines.push(chalk.bold('  排名  科室名称          风险分数  用户数  高危用户  风险等级'));
  lines.push(chalk.gray('  ' + '─'.repeat(55)));

  deptRankings.forEach((dept, idx) => {
    const color = levelColors[dept.level] || chalk.gray;
    lines.push(
      `  ${(idx + 1).toString().padStart(2)}. ${dept.dept_name.padEnd(16)} ` +
      `${dept.risk_score.toFixed(2).padStart(9)} ${dept.user_count.toString().padStart(6)} ` +
      `${dept.high_risk_users.length.toString().padStart(8)} ${color(levelLabels[dept.level])}`
    );
  });

  lines.push(chalk.gray('─'.repeat(60)));

  return lines.join('\n');
}

/**
 * 输出异常趋势摘要
 */
export function formatAnomalySummary(results: AnomalyResult[]): string {
  const stats = {
    total: results.length,
    high_risk: results.filter(r => r.anomaly_level === 'high_risk').length,
    warning: results.filter(r => r.anomaly_level === 'warning').length,
    concern: results.filter(r => r.anomaly_level === 'concern').length,
    normal: results.filter(r => r.anomaly_level === 'normal').length
  };

  const avgScore = results.reduce((sum, r) => sum + r.anomaly_score, 0) / results.length;

  const lines: string[] = [];
  lines.push(chalk.bold('\n📊 异常检测统计'));
  lines.push(chalk.gray('─'.repeat(40)));
  lines.push(`  总用户数: ${stats.total}`);
  lines.push(`  ${chalk.red('高危')}  : ${stats.high_risk}`);
  lines.push(`  ${chalk.yellow('警告')}  : ${stats.warning}`);
  lines.push(`  ${chalk.blue('关注')}  : ${stats.concern}`);
  lines.push(`  ${chalk.green('正常')}  : ${stats.normal}`);
  lines.push(chalk.gray('─'.repeat(40)));
  lines.push(`  平均异常分数: ${avgScore.toFixed(2)}`);
  lines.push(chalk.gray('─'.repeat(40)));

  return lines.join('\n');
}

/**
 * 输出进度条
 */
export function formatProgressBar(current: number, total: number, label?: string): string {
  const width = 30;
  const progress = Math.floor((current / total) * width);
  const bar = '█'.repeat(progress) + '░'.repeat(width - progress);
  const percentage = ((current / total) * 100).toFixed(1);

  const labelText = label ? ` ${label}` : '';
  return chalk.blue(`\n${labelText} [${bar}] ${percentage}% (${current}/${total})`);
}

/**
 * 输出检测报告头部
 */
export function formatReportHeader(title: string): string {
  const lines: string[] = [];
  lines.push(chalk.bold.cyan('\n' + '='.repeat(60)));
  lines.push(chalk.bold.cyan(`  ${title}`));
  lines.push(chalk.bold.cyan('='.repeat(60)));

  return lines.join('\n');
}

/**
 * 动画进度指示器
 */
export function createSpinner(text: string): { succeed: () => void; fail: (err?: string) => void } {
  const frames = ['⠋', '⠙', '⠹', '⠸', '⠼', '⠴', '⠦', '⠧', '⠇', '⠏'];
  let idx = 0;
  let interval: NodeJS.Timeout | null = null;

  interval = setInterval(() => {
    process.stdout.write(`\r${chalk.blue(frames[idx++ % frames.length])} ${text}`);
  }, 100);

  return {
    succeed: () => {
      if (interval) clearInterval(interval);
      process.stdout.write(`\r${chalk.green('✓')} ${text}\n`);
    },
    fail: (err?: string) => {
      if (interval) clearInterval(interval);
      process.stdout.write(`\r${chalk.red('✗')} ${text}${err ? ': ' + err : ''}\n`);
    }
  };
}