/**
 * 报告生成器 - 生成 JSON/CSV 格式检测报告
 */

import * as fs from 'fs';
import * as path from 'path';
import { AnomalyResult, DetectionReport, DeptRiskRank } from './types';

/**
 * 报告生成器类
 */
export class ReportGenerator {
  private reportDir: string;

  constructor(reportDir: string = './reports') {
    this.reportDir = reportDir;
    this.ensureReportDir();
  }

  /**
   * 确保报告目录存在
   */
  private ensureReportDir(): void {
    if (!fs.existsSync(this.reportDir)) {
      fs.mkdirSync(this.reportDir, { recursive: true });
    }
  }

  /**
   * 生成文件名
   */
  private generateFilename(format: 'json' | 'csv'): string {
    const now = new Date();
    const timestamp = now.toISOString().replace(/[:.]/g, '-').slice(0, 19);
    return `detection-report-${timestamp}.${format}`;
  }

  /**
   * 生成 JSON 报告
   */
  generateJsonReport(results: AnomalyResult[], deptRankings?: DeptRiskRank[]): DetectionReport {
    const stats = {
      total_users: results.length,
      high_risk_count: results.filter(r => r.anomaly_level === 'high_risk').length,
      warning_count: results.filter(r => r.anomaly_level === 'warning').length,
      concern_count: results.filter(r => r.anomaly_level === 'concern').length,
      normal_count: results.filter(r => r.anomaly_level === 'normal').length
    };

    const topRisks = [...results]
      .sort((a, b) => b.anomaly_score - a.anomaly_score)
      .slice(0, 10);

    return {
      generated_at: new Date().toISOString(),
      ...stats,
      top_risks: topRisks,
      dept_rankings: deptRankings || []
    };
  }

  /**
   * 保存 JSON 报告
   */
  saveJsonReport(report: DetectionReport, outputPath?: string): string {
    const filepath = outputPath || path.join(this.reportDir, this.generateFilename('json'));
    fs.writeFileSync(filepath, JSON.stringify(report, null, 2), 'utf-8');
    return filepath;
  }

  /**
   * 生成 CSV 报告
   */
  generateCsvReport(results: AnomalyResult[]): string {
    const headers = [
      'user_id',
      'anomaly_score',
      'anomaly_level',
      'access_frequency',
      'work_hour_deviation',
      'dept_dispersion',
      'privilege_usage',
      'access_freq_dev',
      'work_hour_dev',
      'dept_disp_dev',
      'privilege_dev',
      'timestamp'
    ];

    const lines: string[] = [headers.join(',')];

    results.forEach(r => {
      const row = [
        r.user_id,
        r.anomaly_score.toFixed(4),
        r.anomaly_level,
        (r.features?.access_frequency || 0).toFixed(4),
        (r.features?.work_hour_deviation || 0).toFixed(4),
        (r.features?.dept_dispersion || 0).toFixed(4),
        (r.features?.privilege_usage || 0).toFixed(4),
        (r.ewma_deviations?.access_freq_dev || 0).toFixed(4),
        (r.ewma_deviations?.work_hour_dev || 0).toFixed(4),
        (r.ewma_deviations?.dept_disp_dev || 0).toFixed(4),
        (r.ewma_deviations?.privilege_dev || 0).toFixed(4),
        r.timestamp || ''
      ];
      lines.push(row.join(','));
    });

    return lines.join('\n');
  }

  /**
   * 保存 CSV 报告
   */
  saveCsvReport(results: AnomalyResult[], outputPath?: string): string {
    const csv = this.generateCsvReport(results);
    const filepath = outputPath || path.join(this.reportDir, this.generateFilename('csv'));
    fs.writeFileSync(filepath, csv, 'utf-8');
    return filepath;
  }

  /**
   * 获取报告列表
   */
  listReports(): { filename: string; path: string; created: Date; size: number }[] {
    if (!fs.existsSync(this.reportDir)) {
      return [];
    }

    return fs.readdirSync(this.reportDir)
      .filter(f => f.endsWith('.json') || f.endsWith('.csv'))
      .map(filename => {
        const filepath = path.join(this.reportDir, filename);
        const stats = fs.statSync(filepath);
        return {
          filename,
          path: filepath,
          created: stats.birthtime,
          size: stats.size
        };
      })
      .sort((a, b) => b.created.getTime() - a.created.getTime());
  }
}