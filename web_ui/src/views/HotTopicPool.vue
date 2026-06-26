<template>
  <div class="hot-topic-page">
    <section class="page-head">
      <div>
        <h1>热点选题池</h1>
        <p>从热点来源筛选可创作选题，生成角度后进入高质量创作流程。</p>
      </div>
      <a-space wrap>
        <a-button @click="loadTopics" :loading="loading">刷新</a-button>
        <a-button type="primary" @click="handleCollect" :loading="collecting">手动采集</a-button>
      </a-space>
    </section>

    <section class="filter-bar">
      <a-select v-model="filters.source" placeholder="来源" allow-clear style="width: 180px" @change="loadTopics">
        <a-option v-for="item in sourceOptions" :key="item.value" :value="item.value">
          {{ item.label }}
        </a-option>
      </a-select>
      <a-select v-model="filters.category" placeholder="类目" allow-clear style="width: 180px" @change="loadTopics">
        <a-option v-for="item in categoryOptions" :key="item.value" :value="item.value">
          {{ item.label }}
        </a-option>
      </a-select>
      <a-select v-model="filters.status" placeholder="状态" allow-clear style="width: 150px" @change="loadTopics">
        <a-option value="active">可写</a-option>
        <a-option value="risky">风险过滤</a-option>
      </a-select>
      <a-select v-model="filters.sort" placeholder="排序" style="width: 170px" @change="loadTopics">
        <a-option value="heat">热度优先</a-option>
        <a-option value="writable">可写性优先</a-option>
        <a-option value="time">最新采集</a-option>
      </a-select>
      <a-select v-model="filters.limit" placeholder="数量" style="width: 120px" @change="loadTopics">
        <a-option :value="20">20 条</a-option>
        <a-option :value="50">50 条</a-option>
        <a-option :value="100">100 条</a-option>
      </a-select>
      <a-button @click="resetFilters">清空筛选</a-button>
    </section>

    <a-alert v-if="loadError" type="warning" class="inline-alert">
      {{ loadError }}
    </a-alert>

    <section class="topic-summary">
      <div class="metric">
        <div class="metric-value">{{ totalCount }}</div>
        <div class="metric-label">当前热点</div>
      </div>
      <div class="metric">
        <div class="metric-value">{{ activeSourceCount }}</div>
        <div class="metric-label">来源数</div>
      </div>
      <div class="metric">
        <div class="metric-value">{{ activeCategoryCount }}</div>
        <div class="metric-label">类目数</div>
      </div>
    </section>

    <a-spin :loading="loading" class="topic-spin">
      <div v-if="topics.length" class="topic-grid">
        <article v-for="topic in topics" :key="topicKey(topic)" class="topic-card">
          <div class="topic-card-head">
            <div class="topic-title-wrap">
              <a-tag color="arcoblue">{{ displaySource(topic) }}</a-tag>
              <a-tag v-if="topic.category" color="green">{{ topic.category }}</a-tag>
              <a-tag :color="statusColor(topic.status)">{{ statusText(topic.status) }}</a-tag>
            </div>
            <div class="hotness">热度 {{ formatHotness(topic) }}</div>
          </div>

          <h2>{{ displayTitle(topic) }}</h2>
          <p class="topic-summary-text">{{ displaySummary(topic) }}</p>

          <div class="topic-meta">
            <span>{{ displayTime(topic) }}</span>
            <a-link v-if="displayUrl(topic)" :href="displayUrl(topic)" target="_blank">原文</a-link>
          </div>

          <div v-if="topicAngles(topic).length" class="angle-list">
            <div
              v-for="(angle, index) in topicAngles(topic)"
              :key="`${topicKey(topic)}-angle-${index}`"
              class="angle-item"
            >
              <div class="angle-main">
                <strong>{{ displayAngleTitle(angle, index) }}</strong>
                <span>{{ displayAngleSummary(angle) }}</span>
              </div>
              <a-button size="mini" type="outline" @click="goCompose(topic, angle)">去创作</a-button>
            </div>
          </div>

          <div class="topic-actions">
            <a-button
              type="outline"
              size="small"
              :loading="isGenerating(topic)"
              @click="handleGenerateAngles(topic)"
            >
              一键生成选题角度
            </a-button>
            <a-button type="primary" size="small" @click="goCompose(topic)">
              进入高质量创作
            </a-button>
          </div>
        </article>
      </div>

      <a-empty v-else description="暂无热点选题，点击手动采集或调整筛选条件" />
    </a-spin>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import {
  collectHotTopics,
  generateHotTopicAngles,
  getHotTopicMeta,
  listHotTopics,
  type HotTopic,
  type HotTopicAngle,
} from '@/api/hotTopics'

type Option = {
  value: string
  label: string
}

const router = useRouter()

const fallbackSources: Option[] = [
  { value: 'weibo', label: '微博' },
  { value: 'zhihu', label: '知乎' },
  { value: 'baidu', label: '百度' },
  { value: 'toutiao', label: '头条' },
  { value: '36kr', label: '36氪' },
  { value: 'csdn', label: 'CSDN' },
  { value: 'juejin', label: '掘金' },
]

const fallbackCategories: Option[] = [
  { value: '商业增长', label: '商业增长' },
  { value: '科技 AI', label: '科技 AI' },
  { value: '行业分析', label: '行业分析' },
  { value: '社会热点', label: '社会热点' },
]

const filters = reactive({
  source: '',
  category: '',
  status: 'active',
  sort: 'heat',
  limit: 50,
})

const topics = ref<HotTopic[]>([])
const total = ref(0)
const loading = ref(false)
const collecting = ref(false)
const loadError = ref('')
const generatingIds = ref<string[]>([])
const metaSources = ref<Option[]>([])
const metaCategories = ref<Option[]>([])

const normalizeList = (payload: any): HotTopic[] => {
  const data = payload?.data || payload || {}
  const raw = Array.isArray(data)
    ? data
    : Array.isArray(data.items)
      ? data.items
      : Array.isArray(data.list)
        ? data.list
        : Array.isArray(data.records)
          ? data.records
          : Array.isArray(data.data)
            ? data.data
            : []
  return raw.filter(Boolean).map((item: any, index: number) => ({
    ...item,
    id: item.id ?? item.topic_id ?? item.key ?? `topic_${index + 1}`,
  }))
}

const normalizeTotal = (payload: any, fallback: number) => {
  const data = payload?.data || payload || {}
  const value = Number(data.total)
  return Number.isFinite(value) ? value : fallback
}

const normalizeAngles = (payload: any): HotTopicAngle[] => {
  const data = payload?.data || payload || {}
  const raw = Array.isArray(data)
    ? data
    : Array.isArray(data.angles)
      ? data.angles
      : Array.isArray(data.items)
        ? data.items
        : Array.isArray(data.data)
          ? data.data
          : []
  return raw.map((item: any) => (typeof item === 'string' ? { title: item, angle: item } : item)).filter(Boolean)
}

const toOption = (value: string): Option => ({
  value,
  label: sourceLabel(value) || categoryLabel(value) || value,
})

const sourceLabel = (value: string) => fallbackSources.find((item) => item.value === value)?.label || ''
const categoryLabel = (value: string) => fallbackCategories.find((item) => item.value === value)?.label || ''

const sourceOptions = computed(() => {
  const base = metaSources.value.length ? metaSources.value : fallbackSources
  const values = new Set(base.map((item) => item.value))
  topics.value.forEach((topic) => {
    if (topic.source) values.add(String(topic.source))
  })
  return Array.from(values).map(toOption)
})

const categoryOptions = computed(() => {
  const base = metaCategories.value.length ? metaCategories.value : fallbackCategories
  const values = new Set(base.map((item) => item.value))
  topics.value.forEach((topic) => {
    if (topic.category) values.add(String(topic.category))
  })
  return Array.from(values).map(toOption)
})

const totalCount = computed(() => total.value || topics.value.length)
const activeSourceCount = computed(() => new Set(topics.value.map((item) => item.source).filter(Boolean)).size)
const activeCategoryCount = computed(() => new Set(topics.value.map((item) => item.category).filter(Boolean)).size)

const topicKey = (topic: HotTopic) => String(topic.id || topic.title || topic.topic)

const displayTitle = (topic: HotTopic) => {
  return String(topic.title || topic.topic || topic.name || '未命名热点')
}

const displaySummary = (topic: HotTopic) => {
  return String(topic.summary || topic.material || topic.description || '暂无摘要')
}

const displaySource = (topic: HotTopic) => {
  const source = String(topic.source || 'unknown')
  return sourceLabel(source) || source
}

const displayUrl = (topic: HotTopic) => {
  return String(topic.url || topic.link || '').trim()
}

const displayTime = (topic: HotTopic) => {
  const value = topic.collected_at || topic.published_at || topic.created_at || topic.updated_at
  if (!value) return '时间未知'
  return String(value).replace('T', ' ').slice(0, 16)
}

const formatHotness = (topic: HotTopic) => {
  const value = Number(topic.hotness ?? topic.heat ?? topic.score ?? 0)
  if (!Number.isFinite(value)) return '-'
  return new Intl.NumberFormat('zh-CN', { maximumFractionDigits: 1 }).format(value)
}

const statusText = (status?: string) => {
  if (status === 'selected') return '已选用'
  if (status === 'archived') return '已归档'
  if (status === 'risky') return '风险过滤'
  return '可写'
}

const statusColor = (status?: string) => {
  if (status === 'selected') return 'green'
  if (status === 'archived') return 'gray'
  if (status === 'risky') return 'red'
  return 'green'
}

const topicAngles = (topic: HotTopic) => {
  return Array.isArray(topic.angles) ? topic.angles : []
}

const displayAngleTitle = (angle: HotTopicAngle, index: number) => {
  return String(angle.title || angle.topic || angle.angle || `角度 ${index + 1}`)
}

const displayAngleSummary = (angle: HotTopicAngle) => {
  return String(angle.summary || angle.material || angle.reason || '')
}

const isGenerating = (topic: HotTopic) => {
  return generatingIds.value.includes(topicKey(topic))
}

const setGenerating = (topic: HotTopic, value: boolean) => {
  const key = topicKey(topic)
  generatingIds.value = value
    ? Array.from(new Set([...generatingIds.value, key]))
    : generatingIds.value.filter((item) => item !== key)
}

const buildMaterial = (topic: HotTopic, angle?: HotTopicAngle) => {
  const lines = [
    `热点来源：${displaySource(topic)}`,
    topic.category ? `内容类目：${topic.category}` : '',
    `热点摘要：${displaySummary(topic)}`,
    displayUrl(topic) ? `参考链接：${displayUrl(topic)}` : '',
    angle ? `选题角度：${displayAngleTitle(angle, 0)}` : '',
    angle && displayAngleSummary(angle) ? `角度说明：${displayAngleSummary(angle)}` : '',
  ]
  return lines.filter(Boolean).join('\n')
}

const loadTopics = async () => {
  loading.value = true
  loadError.value = ''
  try {
    const data = await listHotTopics({
      source: filters.source,
      category: filters.category,
      status: filters.status,
      sort: filters.sort,
      limit: filters.limit,
    })
    const nextTopics = normalizeList(data)
    topics.value = nextTopics
    total.value = normalizeTotal(data, nextTopics.length)
  } catch (e: any) {
    topics.value = []
    total.value = 0
    loadError.value = String(e || '热点选题接口暂不可用')
  } finally {
    loading.value = false
  }
}

const handleCollect = async () => {
  collecting.value = true
  try {
    const data = await collectHotTopics({
      source: filters.source,
      limit: filters.limit,
    })
    const count = Number(data?.total ?? 0)
    Message.success(Number.isFinite(count) ? `采集完成：${count} 条` : '采集完成')
    await loadTopics()
  } catch (e: any) {
    Message.error(String(e || '手动采集失败'))
  } finally {
    collecting.value = false
  }
}

const handleGenerateAngles = async (topic: HotTopic) => {
  if (!topic.id) {
    Message.warning('当前热点缺少 ID，无法生成选题角度')
    return
  }
  setGenerating(topic, true)
  try {
    const data = await generateHotTopicAngles(topic.id)
    const angles = normalizeAngles(data)
    if (!angles.length) {
      Message.warning('未生成可用角度')
      return
    }
    topic.angles = angles
    Message.success('已生成选题角度')
  } catch (e: any) {
    Message.error(String(e || '生成选题角度失败'))
  } finally {
    setGenerating(topic, false)
  }
}

const goCompose = (topic: HotTopic, angle?: HotTopicAngle) => {
  const selectedTitle = angle ? displayAngleTitle(angle, 0) : displayTitle(topic)
  router.push({
    path: '/workspace/high-quality-compose',
    query: {
      topic: selectedTitle,
      material: buildMaterial(topic, angle),
      category: String(angle?.category || topic.category || filters.category || ''),
    },
  })
}

const resetFilters = () => {
  filters.source = ''
  filters.category = ''
  filters.status = 'active'
  filters.sort = 'heat'
  filters.limit = 50
  loadTopics()
}

const loadMeta = async () => {
  try {
    const meta = await getHotTopicMeta()
    if (Array.isArray(meta?.sources)) {
      metaSources.value = meta.sources
        .map((item) => ({ value: String(item.key || ''), label: String(item.label || item.key || '') }))
        .filter((item) => item.value)
    }
    if (Array.isArray(meta?.categories)) {
      metaCategories.value = meta.categories
        .map((item) => ({ value: String(item || ''), label: String(item || '') }))
        .filter((item) => item.value)
    }
  } catch {
    // ignore meta fallback
  }
}

onMounted(() => {
  loadMeta()
  loadTopics()
})
</script>

<style scoped>
.hot-topic-page {
  display: grid;
  gap: 14px;
  width: 100%;
}

.page-head {
  border: 1px solid #dce5f5;
  border-radius: 12px;
  background: #ffffff;
  padding: 18px;
  display: flex;
  align-items: flex-start;
  justify-content: space-between;
  gap: 16px;
}

.page-head h1 {
  margin: 0;
  color: #0f172a;
  font-size: 24px;
  line-height: 1.2;
}

.page-head p {
  margin: 8px 0 0;
  color: #64748b;
}

.filter-bar {
  border: 1px solid #dce5f5;
  border-radius: 12px;
  background: #ffffff;
  padding: 12px;
  display: flex;
  flex-wrap: wrap;
  gap: 10px;
  align-items: center;
}

.inline-alert {
  width: 100%;
}

.topic-summary {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 12px;
}

.metric {
  border: 1px solid #dce5f5;
  border-radius: 10px;
  background: #ffffff;
  padding: 14px;
}

.metric-value {
  color: #0f172a;
  font-size: 24px;
  font-weight: 700;
  line-height: 1.1;
}

.metric-label {
  margin-top: 6px;
  color: #64748b;
  font-size: 13px;
}

.topic-spin {
  width: 100%;
}

.topic-grid {
  display: grid;
  grid-template-columns: repeat(auto-fill, minmax(320px, 1fr));
  gap: 12px;
}

.topic-card {
  min-height: 280px;
  border: 1px solid #dce5f5;
  border-radius: 12px;
  background: #ffffff;
  padding: 14px;
  display: flex;
  flex-direction: column;
  gap: 10px;
}

.topic-card-head {
  display: flex;
  justify-content: space-between;
  gap: 8px;
  align-items: flex-start;
}

.topic-title-wrap {
  display: flex;
  flex-wrap: wrap;
  gap: 6px;
}

.hotness {
  color: #ef7f1a;
  font-size: 13px;
  font-weight: 700;
  white-space: nowrap;
}

.topic-card h2 {
  margin: 0;
  color: #0f172a;
  font-size: 17px;
  line-height: 1.35;
}

.topic-summary-text {
  margin: 0;
  color: #475569;
  line-height: 1.55;
  display: -webkit-box;
  -webkit-line-clamp: 3;
  -webkit-box-orient: vertical;
  overflow: hidden;
}

.topic-meta {
  color: #64748b;
  font-size: 13px;
  display: flex;
  justify-content: space-between;
  gap: 10px;
}

.angle-list {
  border-top: 1px dashed #d7e3f7;
  padding-top: 8px;
  display: grid;
  gap: 8px;
}

.angle-item {
  border: 1px solid #e6edf8;
  border-radius: 8px;
  padding: 8px;
  display: flex;
  gap: 8px;
  align-items: center;
  justify-content: space-between;
}

.angle-main {
  min-width: 0;
  display: grid;
  gap: 3px;
}

.angle-main strong {
  color: #0f172a;
  font-size: 13px;
  line-height: 1.3;
}

.angle-main span {
  color: #64748b;
  font-size: 12px;
  line-height: 1.35;
}

.topic-actions {
  margin-top: auto;
  display: flex;
  flex-wrap: wrap;
  gap: 8px;
  justify-content: flex-end;
}

@media (max-width: 768px) {
  .page-head {
    display: grid;
  }

  .topic-summary {
    grid-template-columns: 1fr;
  }

  .topic-grid {
    grid-template-columns: 1fr;
  }
}
</style>
