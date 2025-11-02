import React from 'react';

type Point = { x: number; y: number };

export interface SparkLineProps {
  width?: number;
  height?: number;
  data: { date?: string; value: number }[];
  lineColor?: string;
  fillColor?: string;
  strokeWidth?: number;
  padding?: number;
  emptyText?: string;
  // 坐标轴与刻度
  showAxes?: boolean;
  xTicks?: Array<string>; // 与数据等长或为若干标注点（仅渲染匹配索引）
  yTicks?: Array<number>; // 指定Y刻度值；不传则自动生成
  xLabel?: string; // 轴标题，如“天数”
  yLabel?: string; // 轴标题，如“分钟”
  showLastValue?: boolean; // 是否显示末值标注
}

const SparkLine: React.FC<SparkLineProps> = ({
  width = 520,
  height = 160,
  data,
  lineColor = '#1890ff',
  fillColor = 'rgba(24, 144, 255, 0.15)',
  strokeWidth = 2,
  padding = 12,
  emptyText = '暂无趋势数据',
  showAxes = false,
  xTicks,
  yTicks,
  xLabel,
  yLabel,
  showLastValue = true
}) => {
  if (!data || data.length === 0) {
    return (
      <div style={{ width, height, display: 'flex', alignItems: 'center', justifyContent: 'center', color: '#999' }}>
        {emptyText}
      </div>
    );
  }

  // 轴留白：显示坐标轴时左侧/底部留更多空间
  const leftPad = showAxes ? Math.max(padding, 52) : padding;
  const bottomPad = showAxes ? Math.max(padding, 36) : padding;
  const rightPad = padding;
  const topPad = padding;

  const values = data.map(d => Number(d.value ?? 0));
  const minV = Math.min(...values);
  const maxV = Math.max(...values);
  // 防止极端情况（全相等）导致除零
  const vMin = Math.min(minV, maxV);
  const vMax = Math.max(maxV, minV + 1);

  const xStep = (width - leftPad - rightPad) / Math.max(1, data.length - 1);
  const yScale = (v: number) => {
    return topPad + (height - topPad - bottomPad) * (1 - (v - vMin) / (vMax - vMin));
  };

  const points: Point[] = data.map((d, i) => ({
    x: leftPad + i * xStep,
    y: yScale(Number(d.value ?? 0))
  }));

  const pathD = points
    .map((p, i) => (i === 0 ? `M ${p.x},${p.y}` : ` L ${p.x},${p.y}`))
    .join('');

  const fillD =
    `${pathD} L ${leftPad + (data.length - 1) * xStep},${height - bottomPad} ` +
    `L ${leftPad},${height - bottomPad} Z`;

  // 自动生成Y刻度（0/中位/最大附近）
  const autoYTicks = (() => {
    const r: number[] = [];
    const span = vMax - vMin;
    const step = span / 2;
    r.push(vMin);
    r.push(vMin + step);
    r.push(vMax);
    return r;
  })();
  const yTickVals = yTicks && yTicks.length > 0 ? yTicks : autoYTicks;

  // X刻度选择：若传入仅渲染 first/middle/last 的简易模式
  const xTickIdx: number[] = (() => {
    if (!showAxes) return [];
    if (!data.length) return [];
    if (xTicks && xTicks.length === data.length) {
      // 全量刻度时只显示稀疏的几个（首中末）
      return [0, Math.floor((data.length - 1) / 2), data.length - 1];
    }
    // 未提供等长xTicks，按首中末三点渲染
    return [0, Math.floor((data.length - 1) / 2), data.length - 1];
  })();

  const last = points[points.length - 1];
  const lastVal = values[values.length - 1];

  return (
    <svg width={width} height={height} role="img" aria-label="trend sparkline">
      <defs>
        <linearGradient id="sparkFill" x1="0" y1="0" x2="0" y2="1">
          <stop offset="0%" stopColor={fillColor} />
          <stop offset="100%" stopColor="rgba(24, 144, 255, 0)" />
        </linearGradient>
      </defs>

      {/* 辅助网格 */ }
      {Array.from({ length: 4 }).map((_, i) => {
        const y = topPad + ((height - topPad - bottomPad) / 3) * i;
        return <line key={i} x1={leftPad} y1={y} x2={width - rightPad} y2={y} stroke="#f0f0f0" strokeWidth={1} />;
      })}

      {/* 坐标轴 */}
      {showAxes && (
        <g>
          {/* Y轴 */}
          <line x1={leftPad} y1={topPad} x2={leftPad} y2={height - bottomPad} stroke="#d9d9d9" />
          {/* X轴 */}
          <line x1={leftPad} y1={height - bottomPad} x2={width - rightPad} y2={height - bottomPad} stroke="#d9d9d9" />

          {/* Y轴刻度与文字 */}
          {yTickVals.map((tv, i) => {
            const y = yScale(tv);
            const label = Number.isInteger(tv) ? String(tv) : tv.toFixed(0);
            return (
              <g key={i}>
                <line x1={leftPad - 4} y1={y} x2={leftPad} y2={y} stroke="#d9d9d9" />
                <text x={leftPad - 6} y={y + 3} fontSize="11" textAnchor="end" fill="#8c8c8c">{label}</text>
              </g>
            );
          })}

          {/* X轴刻度与文字（首-中-末） */}
          {xTickIdx.map((idx, i) => {
            const p = points[idx];
            const raw = data[idx]?.date ?? '';
            const label = (xTicks && xTicks.length === data.length) ? (xTicks[idx] || raw) : raw;
            return (
              <g key={i}>
                <line x1={p.x} y1={height - bottomPad} x2={p.x} y2={height - bottomPad + 4} stroke="#d9d9d9" />
                <text x={p.x} y={height - bottomPad + 16} fontSize="11" textAnchor="middle" fill="#8c8c8c">{label}</text>
              </g>
            );
          })}

          {/* 轴标题 */}
          {yLabel ? (
            <text
              x={Math.max(6, leftPad - 34)}
              y={(height - topPad - bottomPad) / 2 + topPad}
              fontSize="11"
              fill="#8c8c8c"
              textAnchor="middle"
              transform={`rotate(-90 ${Math.max(6, leftPad - 34)}, ${(height - topPad - bottomPad) / 2 + topPad})`}
            >
              {yLabel}
            </text>
          ) : null}
          {xLabel ? (
            <text
              x={(width - leftPad - rightPad) / 2 + leftPad}
              y={height - 4}
              fontSize="11"
              fill="#8c8c8c"
              textAnchor="middle"
            >
              {xLabel}
            </text>
          ) : null}
        </g>
      )}

      {/* 填充区域 */}
      <path d={fillD} fill="url(#sparkFill)" stroke="none" />

      {/* 折线 */}
      <path d={pathD} fill="none" stroke={lineColor} strokeWidth={strokeWidth} strokeLinecap="round" />

      {/* 终点高亮与末值 */}
      <circle cx={last.x} cy={last.y} r={3.5} fill={lineColor} />
      {showLastValue ? (
        <text x={last.x + 6} y={last.y - 6} fontSize="12" fill="#555">{String(lastVal)}</text>
      ) : null}
    </svg>
  );
};

export default SparkLine;