<template>
  <div ref="chartRef" class="chart-container"></div>
</template>

<script setup>
import { watch } from 'vue'
import { useChart } from '@/composables/useChart'

const props = defineProps({
  options: { type: Object, default: () => ({}) },
})

const { chartRef, setOption } = useChart({ options: props.options })

watch(() => props.options, (newOpts) => {
  if (newOpts) {
    setOption(newOpts)
  }
}, { deep: true })
</script>

<style scoped>
.chart-container {
  width: 100%;
  height: 100%;
  min-height: 200px;
}
</style>
