import http from './http'

export type HotTopicSort = 'heat' | 'time' | 'writable'

export interface HotTopicListParams {
  source?: string
  category?: string
  status?: string
  sort?: HotTopicSort | string
  limit?: number
}

export interface HotTopic {
  id: string | number
  title?: string
  topic?: string
  summary?: string
  material?: string
  source?: string
  category?: string
  status?: string
  hotness?: number
  heat?: number
  score?: number
  url?: string
  link?: string
  collected_at?: string | null
  published_at?: string | null
  created_at?: string | null
  updated_at?: string | null
  angles?: HotTopicAngle[]
  [key: string]: any
}

export interface HotTopicAngle {
  title?: string
  topic?: string
  angle?: string
  summary?: string
  material?: string
  reason?: string
  category?: string
  [key: string]: any
}

export interface HotTopicListResponse {
  items?: HotTopic[]
  list?: HotTopic[]
  records?: HotTopic[]
  data?: HotTopic[]
  total?: number
}

export interface HotTopicAnglesResponse {
  angles?: Array<HotTopicAngle | string>
  items?: Array<HotTopicAngle | string>
  data?: Array<HotTopicAngle | string>
}

export interface HotTopicMeta {
  sources: Array<{ key: string; label: string }>
  categories: string[]
  statuses: Array<{ key: string; label: string }>
}

export const getHotTopicMeta = () => {
  return http.get<HotTopicMeta>('/wx/hot-topics/meta')
}

export const listHotTopics = (params: HotTopicListParams = {}) => {
  return http.get<HotTopicListResponse | HotTopic[]>('/wx/hot-topics', {
    params: {
      source: params.source || undefined,
      category: params.category || undefined,
      status: params.status || undefined,
      sort: params.sort || undefined,
      limit: params.limit || undefined,
    },
  })
}

export const collectHotTopics = (payload: Partial<HotTopicListParams> = {}) => {
  const sources = payload.source ? [payload.source] : []
  return http.post<{ created?: number; updated?: number; skipped?: number; total?: number; message?: string }>(
    '/wx/hot-topics/collect',
    {
      sources,
      limit_per_source: payload.limit || 50,
    }
  )
}

export const generateHotTopicAngles = (id: string | number) => {
  return http.post<HotTopicAnglesResponse | Array<HotTopicAngle | string>>(
    `/wx/hot-topics/${encodeURIComponent(String(id))}/angles`
  )
}
