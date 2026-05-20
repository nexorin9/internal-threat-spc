/**
 * Python 进程调用封装 - 通过 child_process 调用 Python 检测引擎
 */

import { spawn } from 'child_process';
import * as fs from 'fs';
import * as path from 'path';
import { AnomalyResult, DetectionReport, CLIConfig } from './types';

export interface PythonBridgeOptions {
  pythonPath?: string;
  timeout?: number;
  cacheDir?: string;
}

/**
 * Python检测引擎调用器
 */
export class PythonBridge {
  private pythonPath: string;
  private timeout: number;
  private cacheDir: string;

  constructor(options: PythonBridgeOptions = {}) {
    this.pythonPath = options.pythonPath || 'python';
    this.timeout = options.timeout || 60000;
    this.cacheDir = options.cacheDir || path.join(process.cwd(), '.cache');
  }

  /**
   * 调用Python检测引擎
   */
  async callDetector(dataDir: string, outputPath?: string): Promise<AnomalyResult[]> {
    return new Promise((resolve, reject) => {
      const scriptPath = path.join(__dirname, '..', '..', 'src', 'cli.py');

      const args = [
        '-m', 'src.cli',
        'detect',
        '--data-dir', dataDir,
        '--format', 'json',
        ...(outputPath ? ['--output', outputPath] : [])
      ].filter(arg => arg !== '');

      const proc = spawn(this.pythonPath, args, {
        cwd: path.join(__dirname, '..', '..'),
        stdio: ['pipe', 'pipe', 'pipe']
      });

      let stdout = '';
      let stderr = '';

      proc.stdout.on('data', (data) => {
        stdout += data.toString();
      });

      proc.stderr.on('data', (data) => {
        stderr += data.toString();
      });

      proc.on('error', (err) => {
        reject(new Error(`Failed to start Python process: ${err.message}`));
      });

      const timeoutId = setTimeout(() => {
        proc.kill();
        reject(new Error('Python process timed out'));
      }, this.timeout);

      proc.on('close', (code) => {
        clearTimeout(timeoutId);

        if (code !== 0) {
          reject(new Error(`Python process exited with code ${code}: ${stderr}`));
          return;
        }

        try {
          // Find JSON in output - look for complete JSON objects
          const match = stdout.match(/\{[\s\S]*\}/);
          if (match) {
            resolve(JSON.parse(match[0]));
          } else {
            reject(new Error('No JSON output found from Python'));
          }
        } catch (err) {
          const error = err instanceof Error ? err : new Error(String(err));
          reject(new Error(`Failed to parse Python output: ${error.message}`));
        }
      });
    });
  }

  /**
   * 生成检测报告
   */
  async generateReport(dataDir: string, format: 'json' | 'csv' = 'json', outputPath?: string): Promise<string> {
    // Use detect command and format output as report (no separate report command in Python CLI)
    const detectionResult = await this.callDetector(dataDir, outputPath);
    // callDetector returns {timestamp, total_users, results: AnomalyResult[]}
    const results = (detectionResult as any).results || [];
    const timestamp = (detectionResult as any).timestamp || new Date().toISOString();
    const totalUsers = results.length;

    const report = {
      timestamp,
      total_users: totalUsers,
      format,
      results
    };

    if (format === 'csv' && outputPath) {
      // Generate CSV format
      const header = 'user_id,anomaly_score,anomaly_level,detected_features,details\n';
      const rows = (report.results as any[]).map(r =>
        `"${r.user_id}",${r.anomaly_score},"${r.anomaly_level}","${(r.detected_features || []).join(';')}","${r.details || ''}"`
      ).join('\n');
      return header + rows;
    }

    return JSON.stringify(report, null, 2);
  }

  /**
   * 健康检查
   */
  async healthCheck(): Promise<{ status: string; pythonVersion?: string; dataDir?: string; error?: string }> {
    return new Promise((resolve) => {
      const proc = spawn(this.pythonPath, ['-c', 'import sys; print(sys.version)'], {
        cwd: path.join(__dirname, '..', '..'),
        stdio: ['pipe', 'pipe', 'pipe']
      });

      let stdout = '';
      let stderr = '';

      proc.stdout.on('data', (data) => {
        stdout += data.toString();
      });

      proc.stderr.on('data', (data) => {
        stderr += data.toString();
      });

      proc.on('error', (err) => {
        resolve({ status: 'error', error: err.message });
      });

      const timeoutId = setTimeout(() => {
        proc.kill();
        resolve({ status: 'error', error: 'Timeout' });
      }, 10000);

      proc.on('close', (code) => {
        clearTimeout(timeoutId);

        if (code === 0) {
          resolve({
            status: 'ok',
            pythonVersion: stdout.trim()
          });
        } else {
          resolve({ status: 'error', error: stderr || 'Unknown error' });
        }
      });
    });
  }
}

export const defaultBridge = new PythonBridge();