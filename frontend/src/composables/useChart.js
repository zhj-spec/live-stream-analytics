import { ref, onMounted, onUnmounted, watch } from 'vue'
import * as echarts from 'echarts'

export function useChart(options = {}) {
  const chartRef = ref(null)
  let chartInstance = null

  onMounted(() => {
    if (chartRef.value) {
      chartInstance = echarts.init(chartRef.value, options.theme || 'light')
      if (options.options) {
        chartInstance.setOption(options.options)
      }
    }
  })

  onUnmounted(() => {
    if (chartInstance) {
      chartInstance.dispose()
      chartInstance = null
    }
  })

  // Window resize observer
  let resizeObserver = null
  onMounted(() => {
    if (chartRef.value && typeof ResizeObserver !== 'undefined') {
      resizeObserver = new ResizeObserver(() => {
        chartInstance?.resize()
      })
      resizeObserver.observe(chartRef.value)
    }
  })
  onUnmounted(() => {
    resizeObserver?.disconnect()
  })

  function setOption(option, notMerge = false) {
    if (chartInstance) {
      chartInstance.setOption(option, { notMerge, lazyUpdate: false })
    }
  }

  function clear() {
    chartInstance?.clear()
  }

  function resize() {
    chartInstance?.resize()
  }

  return {
    chartRef,
    setOption,
    clear,
    resize,
    getInstance: () => chartInstance,
  }
}
