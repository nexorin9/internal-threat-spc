/**
 * TypeScript 类型定义 - 内部威胁行为SPC基线检测系统
 */

/**
 * 用户行为事件
 */
export interface UserEvent {
  user_id: string;
  timestamp: string;
  system: string;
  dept_accessed: string;
  action_type: string;
  duration_seconds: number;
  is_authorized: boolean;
}

/**
 * 用户资料
 */
export interface UserProfile {
  user_id: string;
  normal_work_hours: { start: string; end: string };
  usual_depts: string[];
  privilege_level: number;
}

/**
 * 异常检测结果
 */
export interface AnomalyResult {
  user_id: string;
  anomaly_score: number;
  anomaly_level: 'normal' | 'concern' | 'warning' | 'high_risk';
  features: {
    access_frequency: number;
    work_hour_deviation: number;
    dept_dispersion: number;
    privilege_usage: number;
  };
  ewma_deviations: {
    access_freq_dev: number;
    work_hour_dev: number;
    dept_disp_dev: number;
    privilege_dev: number;
  };
  timestamp: string;
}

/**
 * 科室风险排名
 */
export interface DeptRiskRank {
  dept_name: string;
  risk_score: number;
  user_count: number;
  high_risk_users: string[];
  level: 'normal' | 'concern' | 'warning' | 'high_risk';
}

/**
 * 检测报告
 */
export interface DetectionReport {
  generated_at: string;
  total_users: number;
  high_risk_count: number;
  warning_count: number;
  concern_count: number;
  normal_count: number;
  top_risks: AnomalyResult[];
  dept_rankings: DeptRiskRank[];
}

/**
 * CLI 配置
 */
export interface CLIConfig {
  host?: string;
  port?: number;
  output?: string;
  dataDir?: string;
  format?: 'json' | 'csv' | 'table';
  baselinePath?: string;
}