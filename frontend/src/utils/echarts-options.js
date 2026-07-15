/**
 * Default ECharts option factories for common chart types.
 */

import { DEFAULT_CHART_COLORS } from './constants'

/**
 * Create a line chart configuration.
 */
export function createLineChartOptions({ xData = [], series = [], title = '', smooth = true }) {
  return {
    color: DEFAULT_CHART_COLORS,
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis' },
    legend: { bottom: 0, data: series.map(s => s.name) },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '15%', containLabel: true },
    xAxis: { type: 'category', data: xData, boundaryGap: false },
    yAxis: { type: 'value' },
    series: series.map(s => ({
      name: s.name,
      type: 'line',
      smooth,
      data: s.data,
      areaStyle: s.areaStyle,
      lineStyle: s.lineStyle,
    })),
    animationDuration: 500,
  }
}

/**
 * Create a bar chart configuration.
 */
export function createBarChartOptions({ xData = [], series = [], title = '', horizontal = false }) {
  const axisConfig = horizontal
    ? { yAxis: { type: 'category', data: xData }, xAxis: { type: 'value' } }
    : { xAxis: { type: 'category', data: xData }, yAxis: { type: 'value' } }

  return {
    color: DEFAULT_CHART_COLORS,
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'axis', axisPointer: { type: 'shadow' } },
    legend: { bottom: 0, data: series.map(s => s.name) },
    grid: { left: '3%', right: '4%', bottom: '15%', top: '15%', containLabel: true },
    ...axisConfig,
    series: series.map(s => ({
      name: s.name,
      type: 'bar',
      data: s.data,
      itemStyle: s.itemStyle,
    })),
    animationDuration: 500,
  }
}

/**
 * Create a pie chart configuration.
 */
export function createPieChartOptions({ data = [], title = '', radius = ['40%', '70%'] }) {
  return {
    color: DEFAULT_CHART_COLORS,
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { trigger: 'item', formatter: '{b}: {c} ({d}%)' },
    legend: { bottom: 0, type: 'scroll' },
    series: [{
      type: 'pie',
      radius,
      center: ['50%', '45%'],
      data,
      emphasis: {
        itemStyle: { shadowBlur: 10, shadowOffsetX: 0, shadowColor: 'rgba(0,0,0,0.5)' },
      },
      label: { show: false },
    }],
    animationDuration: 500,
  }
}

/**
 * Create a gauge chart configuration.
 */
export function createGaugeChartOptions({ value = 0, title = '', max = 100, name = '' }) {
  return {
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    series: [{
      type: 'gauge',
      startAngle: 210,
      endAngle: -30,
      center: ['50%', '60%'],
      radius: '85%',
      min: 0,
      max,
      splitNumber: 10,
      axisLine: {
        show: true,
        lineStyle: {
          width: 14,
          color: [
            [0.3, '#67e0e3'],
            [0.7, '#37a2da'],
            [1, '#fd666d'],
          ],
        },
      },
      pointer: { length: '60%', width: 6 },
      detail: {
        valueAnimation: true,
        formatter: '{value}',
        fontSize: 20,
        offsetCenter: [0, '70%'],
      },
      data: [{ value, name }],
    }],
    animationDuration: 500,
  }
}

/**
 * Create a heatmap chart configuration.
 */
export function createHeatmapChartOptions({ data = [], title = '', xLabels = [], yLabels = [] }) {
  return {
    title: { text: title, left: 'center', textStyle: { fontSize: 14 } },
    tooltip: { position: 'top' },
    grid: { left: '10%', right: '5%', bottom: '10%', top: '15%' },
    xAxis: { type: 'category', data: xLabels, splitArea: { show: true } },
    yAxis: { type: 'category', data: yLabels, splitArea: { show: true } },
    visualMap: {
      min: 0,
      max: 10,
      calculable: true,
      orient: 'horizontal',
      left: 'center',
      bottom: 0,
    },
    series: [{
      type: 'heatmap',
      data,
      label: { show: false },
      emphasis: {
        itemStyle: { shadowBlur: 10, shadowColor: 'rgba(0,0,0,0.5)' },
      },
    }],
  }
}
