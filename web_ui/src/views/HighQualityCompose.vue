<template>
  <div class="hq-page">
    <section class="hq-hero">
      <div class="hero-copy">
        <h1>高质量创作</h1>
        <p>独立生成公众号级选题、大纲、终稿和质量评估，不影响原创作中台流程。</p>
      </div>
      <a-space wrap>
        <a-tag :color="publishAllowed ? 'green' : result ? 'orange' : 'arcoblue'">
          {{ publishStatusText }}
        </a-tag>
        <a-button @click="loadCategories" :loading="categoryLoading">刷新类目</a-button>
      </a-space>
    </section>

    <div class="compose-grid">
      <section class="compose-panel">
        <a-card title="创作参数" :bordered="false">
          <a-form :model="form" layout="vertical">
            <a-form-item label="内容类目">
              <a-select v-model="form.category" placeholder="选择类目" :loading="categoryLoading">
                <a-option v-for="item in categoryOptions" :key="item.value" :value="item.value">
                  {{ item.label }}
                </a-option>
              </a-select>
              <div v-if="selectedCategory?.description" class="field-tip">
                {{ selectedCategory.description }}
              </div>
            </a-form-item>

            <a-form-item label="主题">
              <a-input v-model="form.topic" placeholder="例如：AI 时代的公众号内容增长方法" allow-clear />
            </a-form-item>

            <a-form-item label="素材">
              <a-textarea
                v-model="form.material"
                placeholder="粘贴文章素材、观点、数据、链接摘要或客户资料"
                :auto-size="{ minRows: 8, maxRows: 14 }"
              />
            </a-form-item>

            <a-row :gutter="12">
              <a-col :xs="24" :md="12">
                <a-form-item label="风格">
                  <a-select v-model="form.style">
                    <a-option v-for="item in styleOptions" :key="item.value" :value="item.value">
                      {{ item.label }}
                    </a-option>
                  </a-select>
                </a-form-item>
              </a-col>
              <a-col :xs="24" :md="12">
                <a-form-item label="篇幅">
                  <a-select v-model="form.length">
                    <a-option v-for="item in lengthOptions" :key="item.value" :value="item.value">
                      {{ item.label }}
                    </a-option>
                  </a-select>
                </a-form-item>
              </a-col>
            </a-row>

            <a-form-item label="选题候选数">
              <a-input-number v-model="form.candidate_count" :min="1" :max="8" style="width: 100%;" />
            </a-form-item>

            <a-space wrap>
              <a-button type="primary" :loading="running" @click="runCompose">
                生成高质量文稿
              </a-button>
              <a-button :disabled="running" @click="resetForm">重置</a-button>
              <a-button :disabled="!markdownContent" @click="copyMarkdown">复制 Markdown</a-button>
            </a-space>
          </a-form>
        </a-card>

        <a-alert v-if="categoryError" type="warning" class="inline-alert">
          {{ categoryError }}
        </a-alert>
      </section>

      <section class="result-panel">
        <a-card title="生成结果" :bordered="false">
          <a-empty v-if="!result && !running" description="暂无生成结果" />
          <a-spin v-else :loading="running" style="width: 100%;">
            <div v-if="result" class="result-stack">
              <div class="score-row">
                <div>
                  <div class="score-value">{{ scoreText }}</div>
                  <div class="score-label">质量评分</div>
                </div>
                <a-progress :percent="scorePercent" :status="scoreStatus" class="score-progress" />
                <a-tag :color="publishAllowed ? 'green' : 'orange'">
                  {{ publishAllowed ? '允许发布' : '建议优化' }}
                </a-tag>
              </div>

              <a-tabs v-model:active-key="activeTab" type="rounded">
                <a-tab-pane key="candidates" title="选题候选">
                  <div v-if="candidateItems.length" class="candidate-list">
                    <article
                      v-for="(item, index) in candidateItems"
                      :key="`candidate-${index}`"
                      class="candidate-item"
                      :class="{ active: selectedCandidateIndex === index }"
                    >
                      <div class="candidate-main">
                        <div class="candidate-index">{{ index + 1 }}</div>
                        <div class="candidate-text">{{ stringifyCandidate(item) }}</div>
                      </div>
                      <a-button size="mini" type="outline" @click="useCandidate(item, index)">选用</a-button>
                    </article>
                  </div>
                  <a-empty v-else description="未返回选题候选" />
                </a-tab-pane>

                <a-tab-pane key="outline" title="大纲">
                  <pre v-if="outlineText" class="content-pre">{{ outlineText }}</pre>
                  <a-empty v-else description="未返回大纲" />
                </a-tab-pane>

                <a-tab-pane key="markdown" title="终稿 Markdown">
                  <a-textarea
                    v-if="markdownContent"
                    v-model="editableMarkdown"
                    class="markdown-editor"
                    :auto-size="{ minRows: 18, maxRows: 32 }"
                  />
                  <a-empty v-else description="未返回 Markdown 终稿" />
                </a-tab-pane>

                <a-tab-pane key="html" title="公众号 HTML 预览">
                  <div v-if="htmlContent" class="wechat-preview" v-html="htmlContent"></div>
                  <a-empty v-else description="未返回公众号 HTML" />
                </a-tab-pane>

                <a-tab-pane key="quality" title="质量报告">
                  <div class="quality-layout">
                    <div>
                      <h3>评估报告</h3>
                      <pre v-if="qualityReportText" class="content-pre">{{ qualityReportText }}</pre>
                      <a-empty v-else description="未返回质量报告" />
                    </div>
                    <div>
                      <h3>优化建议</h3>
                      <a-list v-if="optimizationSuggestions.length" :data="optimizationSuggestions" size="small">
                        <template #item="{ item, index }">
                          <a-list-item>
                            <span class="suggestion-index">{{ index + 1 }}</span>
                            {{ item }}
                          </a-list-item>
                        </template>
                      </a-list>
                      <a-empty v-else description="暂无优化建议" />
                    </div>
                  </div>
                </a-tab-pane>
              </a-tabs>
            </div>
          </a-spin>
        </a-card>
      </section>
    </div>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref, watch } from 'vue'
import { useRoute } from 'vue-router'
import { Message } from '@arco-design/web-vue'
import {
  getHighQualityCategories,
  runHighQualityCompose,
  type HighQualityCategory,
  type HighQualityComposeResult,
} from '@/api/ai'

type CategoryOption = {
  value: string
  label: string
  description: string
}

type SelectOption = {
  value: string
  label: string
}

const fallbackCategories: CategoryOption[] = [
  { value: 'business_growth', label: '商业增长', description: '增长策略、经营复盘、商业观察类内容' },
  { value: 'technology_ai', label: '科技 AI', description: 'AI 工具、技术趋势、数字化实践类内容' },
  { value: 'industry_analysis', label: '行业分析', description: '产业趋势、竞品观察、市场洞察类内容' },
  { value: 'brand_story', label: '品牌故事', description: '品牌表达、创始人故事、案例包装类内容' },
]

const styleOptions: SelectOption[] = [
  { value: 'professional_deep', label: '专业深度' },
  { value: 'insightful_warm', label: '洞察温和' },
  { value: 'sharp_direct', label: '犀利直接' },
  { value: 'storytelling', label: '故事叙事' },
  { value: 'wechat_editorial', label: '公众号编辑部' },
]

const lengthOptions: SelectOption[] = [
  { value: 'short', label: '短篇 800-1200 字' },
  { value: 'medium', label: '中篇 1500-2200 字' },
  { value: 'long', label: '长篇 2500-3500 字' },
]

const form = reactive({
  category: fallbackCategories[0].value,
  topic: '',
  material: '',
  style: styleOptions[0].value,
  length: lengthOptions[1].value,
  candidate_count: 3,
})

const route = useRoute()
const categoryLoading = ref(false)
const running = ref(false)
const categoryError = ref('')
const categories = ref<CategoryOption[]>(fallbackCategories)
const result = ref<HighQualityComposeResult | null>(null)
const editableMarkdown = ref('')
const activeTab = ref('candidates')
const selectedCandidateIndex = ref(-1)

const categoryOptions = computed(() => {
  return categories.value.length ? categories.value : fallbackCategories
})

const selectedCategory = computed(() => {
  return categoryOptions.value.find((item) => item.value === form.category)
})

const candidateItems = computed<Array<string | Record<string, any>>>(() => {
  const data = result.value
  if (!data) return []
  const candidates = data.title_candidates || data.topic_candidates || data.candidates || []
  return Array.isArray(candidates) ? candidates : []
})

const markdownContent = computed(() => editableMarkdown.value || result.value?.markdown_content || '')
const htmlContent = computed(() => result.value?.html_content || '')
const publishAllowed = computed(() => result.value?.publish_allowed === true)
const score = computed(() => {
  const raw = Number(result.value?.quality_score ?? 0)
  if (!Number.isFinite(raw)) return 0
  return Math.max(0, Math.min(100, raw))
})
const scorePercent = computed(() => Number((score.value / 100).toFixed(4)))
const scoreText = computed(() => (result.value ? `${score.value || 0}` : '-'))
const scoreStatus = computed(() => {
  if (score.value >= 85) return 'success'
  if (score.value >= 70) return 'normal'
  return 'warning'
})
const publishStatusText = computed(() => {
  if (!result.value) return '待生成'
  return publishAllowed.value ? '质量通过' : '需优化'
})

const outlineText = computed(() => stringifyBlock(result.value?.outline))
const qualityReportText = computed(() => stringifyBlock(result.value?.quality_report))
const optimizationSuggestions = computed(() => normalizeSuggestions(result.value?.optimization_suggestions))

const normalizeCategory = (item: HighQualityCategory | string, index: number): CategoryOption => {
  if (typeof item === 'string') {
    return {
      value: item,
      label: item,
      description: '',
    }
  }
  const value = String(item.id || item.key || item.name || item.label || `category_${index + 1}`)
  return {
    value,
    label: String(item.label || item.name || item.title || value),
    description: String(item.description || item.desc || ''),
  }
}

const normalizeCategoryResponse = (data: any): CategoryOption[] => {
  const raw = Array.isArray(data)
    ? data
    : Array.isArray(data?.categories)
      ? data.categories
      : Array.isArray(data?.items)
        ? data.items
        : Array.isArray(data?.data)
          ? data.data
          : []
  return raw
    .filter((item: any) => item && item.enabled !== false)
    .map((item: any, index: number) => normalizeCategory(item, index))
    .filter((item: CategoryOption) => item.value && item.label)
}

const stringifyCandidate = (item: string | Record<string, any>) => {
  if (typeof item === 'string') return item
  return String(item.title || item.topic || item.name || item.label || JSON.stringify(item, null, 2))
}

const stringifyBlock = (value: any) => {
  if (!value) return ''
  if (Array.isArray(value)) {
    return value
      .map((item, index) => {
        if (typeof item === 'string') return `${index + 1}. ${item}`
        return `${index + 1}. ${JSON.stringify(item, null, 2)}`
      })
      .join('\n')
  }
  if (typeof value === 'object') return JSON.stringify(value, null, 2)
  return String(value)
}

const normalizeSuggestions = (value: any): string[] => {
  if (!value) return []
  const list = Array.isArray(value) ? value : String(value).split(/\n+/)
  return list
    .map((item: any) => {
      if (typeof item === 'string') return item.replace(/^[-\d.\s]+/, '').trim()
      return String(item.suggestion || item.title || item.content || JSON.stringify(item))
    })
    .filter((item: string) => item.length > 0)
}

const normalizeResult = (data: any): HighQualityComposeResult => {
  const payload = data?.result || data?.data || data?.payload || data || {}
  const nested = payload?.result && typeof payload.result === 'object' ? payload.result : {}
  return {
    ...nested,
    ...payload,
    markdown_content: payload.markdown_content || nested.markdown_content || payload.local_draft?.content || '',
    html_content: payload.html_content || nested.html_content || payload.local_draft?.metadata?.html_content || '',
    quality_report: payload.quality_report || payload.quality || nested.quality || {},
    optimization_suggestions:
      payload.optimization_suggestions || payload.quality_report?.suggestions || payload.quality?.suggestions || nested.quality?.suggestions || [],
  } as HighQualityComposeResult
}

const loadCategories = async () => {
  categoryLoading.value = true
  categoryError.value = ''
  try {
    const data = await getHighQualityCategories()
    const next = normalizeCategoryResponse(data)
    if (next.length) {
      categories.value = next
      if (!next.some((item) => item.value === form.category)) {
        form.category = next[0].value
      }
    } else {
      categories.value = fallbackCategories
      categoryError.value = '类目接口未返回可用数据，已使用默认类目'
    }
  } catch (e: any) {
    categories.value = fallbackCategories
    categoryError.value = String(e || '类目接口暂不可用，已使用默认类目')
  } finally {
    categoryLoading.value = false
  }
}

const runCompose = async () => {
  const topic = form.topic.trim()
  const material = form.material.trim()
  if (!topic && !material) {
    Message.warning('请填写主题或素材')
    return
  }

  running.value = true
  selectedCandidateIndex.value = -1
  try {
    const data = await runHighQualityCompose({
      category: form.category,
      category_id: form.category,
      topic,
      material,
      style: form.style,
      length: form.length,
      candidate_count: form.candidate_count,
    })
    const next = normalizeResult(data)
    result.value = next
    editableMarkdown.value = next.markdown_content || ''
    activeTab.value = next.markdown_content ? 'markdown' : candidateItems.value.length ? 'candidates' : 'quality'
    Message.success('高质量创作完成')
  } catch (e: any) {
    Message.error(String(e || '高质量创作失败'))
  } finally {
    running.value = false
  }
}

const useCandidate = (item: string | Record<string, any>, index: number) => {
  const text = stringifyCandidate(item)
  form.topic = text
  selectedCandidateIndex.value = index
  Message.success('已写入主题')
}

const copyMarkdown = async () => {
  if (!markdownContent.value) {
    Message.warning('没有可复制的 Markdown')
    return
  }
  try {
    await navigator.clipboard.writeText(markdownContent.value)
    Message.success('已复制 Markdown')
  } catch {
    Message.error('复制失败，请手动复制')
  }
}

const resetForm = () => {
  form.topic = ''
  form.material = ''
  form.style = styleOptions[0].value
  form.length = lengthOptions[1].value
  form.candidate_count = 3
  result.value = null
  editableMarkdown.value = ''
  selectedCandidateIndex.value = -1
  activeTab.value = 'candidates'
}

const applyRoutePrefill = () => {
  const query = route.query || {}
  const topic = Array.isArray(query.topic) ? query.topic[0] : query.topic
  const material = Array.isArray(query.material) ? query.material[0] : query.material
  const category = Array.isArray(query.category) ? query.category[0] : query.category
  if (typeof topic === 'string' && topic.trim()) form.topic = topic.trim()
  if (typeof material === 'string' && material.trim()) form.material = material.trim()
  if (typeof category === 'string' && category.trim()) form.category = category.trim()
}

watch(
  () => result.value?.markdown_content,
  (value) => {
    editableMarkdown.value = value || ''
  }
)

onMounted(() => {
  applyRoutePrefill()
  loadCategories()
})
</script>

<style scoped>
.hq-page {
  padding: 4px;
  color: var(--text-2);
}

.hq-hero {
  display: flex;
  justify-content: space-between;
  gap: 16px;
  align-items: center;
  padding: 18px 20px;
  border: 1px solid #dce5f5;
  border-radius: 14px;
  background: #ffffff;
  margin-bottom: 14px;
}

.hero-copy {
  min-width: 0;
}

.hero-copy h1 {
  margin: 0;
  color: var(--text-1);
  font-size: 24px;
  line-height: 1.25;
}

.hero-copy p {
  margin: 6px 0 0;
  color: var(--text-3);
  line-height: 1.6;
}

.compose-grid {
  display: grid;
  grid-template-columns: minmax(320px, 420px) minmax(0, 1fr);
  gap: 14px;
  align-items: start;
}

.compose-panel,
.result-panel {
  min-width: 0;
}

.compose-panel {
  position: sticky;
  top: 0;
}

.field-tip {
  margin-top: 6px;
  color: var(--text-3);
  font-size: 12px;
  line-height: 1.5;
}

.inline-alert {
  margin-top: 12px;
}

.result-stack {
  display: grid;
  gap: 14px;
}

.score-row {
  display: grid;
  grid-template-columns: 96px minmax(120px, 1fr) auto;
  gap: 14px;
  align-items: center;
  padding: 12px;
  border: 1px solid #dce5f5;
  border-radius: 10px;
  background: #f8fbff;
}

.score-value {
  font-size: 28px;
  font-weight: 800;
  color: #0f172a;
  line-height: 1;
}

.score-label {
  margin-top: 4px;
  font-size: 12px;
  color: var(--text-3);
}

.score-progress {
  min-width: 0;
}

.candidate-list {
  display: grid;
  gap: 10px;
}

.candidate-item {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  align-items: center;
  padding: 10px 12px;
  border: 1px solid #dce5f5;
  border-radius: 10px;
  background: #ffffff;
}

.candidate-item.active {
  border-color: #16a34a;
  background: #f0fdf4;
}

.candidate-main {
  display: flex;
  gap: 10px;
  align-items: flex-start;
  min-width: 0;
}

.candidate-index {
  width: 22px;
  height: 22px;
  border-radius: 999px;
  background: #eef4ff;
  color: #1d4ed8;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  font-weight: 700;
  flex: 0 0 auto;
}

.candidate-text {
  color: var(--text-1);
  line-height: 1.6;
  word-break: break-word;
}

.content-pre {
  margin: 0;
  padding: 12px;
  min-height: 220px;
  white-space: pre-wrap;
  word-break: break-word;
  border: 1px solid #dce5f5;
  border-radius: 10px;
  background: #fbfdff;
  color: var(--text-2);
  font-family: 'SFMono-Regular', 'JetBrains Mono', 'Menlo', monospace;
  font-size: 13px;
  line-height: 1.7;
}

.markdown-editor {
  width: 100%;
  font-family: 'SFMono-Regular', 'JetBrains Mono', 'Menlo', monospace;
  font-size: 13px;
  line-height: 1.7;
}

.wechat-preview {
  width: 100%;
  max-width: 760px;
  min-height: 360px;
  margin: 0 auto;
  padding: 28px 24px;
  border: 1px solid #dce5f5;
  border-radius: 10px;
  background: #ffffff;
  color: #1f2937;
  line-height: 1.9;
  overflow-wrap: break-word;
}

.wechat-preview :deep(img) {
  max-width: 100%;
  height: auto;
  display: block;
  margin: 12px auto;
}

.wechat-preview :deep(h1),
.wechat-preview :deep(h2),
.wechat-preview :deep(h3) {
  margin: 18px 0 10px;
  color: #111827;
  line-height: 1.4;
}

.wechat-preview :deep(p) {
  margin: 10px 0;
}

.wechat-preview :deep(blockquote) {
  margin: 12px 0;
  padding: 8px 12px;
  border-left: 3px solid #16a34a;
  background: #f7fee7;
  color: #365314;
}

.quality-layout {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(260px, 360px);
  gap: 14px;
  align-items: start;
}

.quality-layout h3 {
  margin: 0 0 10px;
  color: var(--text-1);
  font-size: 15px;
}

.suggestion-index {
  display: inline-flex;
  align-items: center;
  justify-content: center;
  width: 20px;
  height: 20px;
  margin-right: 8px;
  border-radius: 999px;
  background: #fff7ed;
  color: #c2410c;
  font-size: 12px;
  font-weight: 700;
}

:deep(.arco-card) {
  border: 1px solid #dce5f5;
}

:deep(.arco-tabs-content) {
  padding-top: 12px;
}

@media (max-width: 1180px) {
  .compose-grid,
  .quality-layout {
    grid-template-columns: 1fr;
  }

  .compose-panel {
    position: static;
  }
}

@media (max-width: 768px) {
  .hq-page {
    padding: 0;
  }

  .hq-hero,
  .score-row,
  .candidate-item {
    grid-template-columns: 1fr;
    align-items: flex-start;
  }

  .hq-hero {
    flex-direction: column;
  }
}
</style>
