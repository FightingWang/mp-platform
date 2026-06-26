import http from './http'

export interface WeChatAccount {
  id?: string
  account_id?: string
  account_name?: string
  name?: string
  mp_name?: string
  app_id?: string
  appid?: string
  app_id_set?: boolean
  app_secret_set?: boolean
  secret_set?: boolean
  is_default?: boolean
  default?: boolean
  status?: number | boolean
  enabled?: boolean
  remark?: string
  created_at?: string | null
  updated_at?: string | null
}

export interface WeChatAccountListResponse {
  list?: WeChatAccount[]
  items?: WeChatAccount[]
  records?: WeChatAccount[]
  total?: number
  page?: {
    limit?: number
    offset?: number
  }
}

export interface WeChatAccountPayload {
  account_name: string
  app_id: string
  app_secret?: string
  is_default?: boolean
  status?: number | boolean
  remark?: string
}

export const getWechatAccountId = (account: WeChatAccount | null | undefined) => {
  return String(account?.id || account?.account_id || account?.app_id || account?.appid || '').trim()
}

export const getWechatAccountName = (account: WeChatAccount | null | undefined) => {
  return String(account?.account_name || account?.name || account?.mp_name || account?.app_id || account?.appid || '').trim()
}

export const getWechatAccountAppId = (account: WeChatAccount | null | undefined) => {
  return String(account?.app_id || account?.appid || '').trim()
}

export const isWechatAccountEnabled = (account: WeChatAccount | null | undefined) => {
  if (!account) return false
  if (typeof account.enabled === 'boolean') return account.enabled
  if (typeof account.status === 'boolean') return account.status
  if (typeof account.status === 'number') return account.status !== 0
  return true
}

export const normalizeWechatAccountList = (payload: any): WeChatAccount[] => {
  const data = payload?.data || payload || {}
  if (Array.isArray(data)) return data
  if (Array.isArray(data.list)) return data.list
  if (Array.isArray(data.items)) return data.items
  if (Array.isArray(data.records)) return data.records
  return []
}

export const getWechatAccountTotal = (payload: any, fallback: number) => {
  const data = payload?.data || payload || {}
  const total = Number(data.total)
  return Number.isFinite(total) ? total : fallback
}

export const maskWechatAppId = (appId: string) => {
  const value = String(appId || '').trim()
  if (!value) return '-'
  if (value.length <= 10) return value
  return `${value.slice(0, 6)}...${value.slice(-4)}`
}

const BASE_URL = '/wx/wechat/accounts'

export const listWechatAccounts = (params?: {
  page?: number
  pageSize?: number
  offset?: number
  limit?: number
  keyword?: string
  enabled?: boolean
}) => {
  const pageSize = params?.pageSize || params?.limit || 20
  const offset = typeof params?.offset === 'number' ? params.offset : Math.max(0, (params?.page || 0) * pageSize)
  return http.get<WeChatAccountListResponse>(BASE_URL, {
    params: {
      offset,
      limit: pageSize,
      keyword: params?.keyword || '',
      enabled: params?.enabled,
    },
  })
}

export const createWechatAccount = (data: WeChatAccountPayload) => {
  return http.post<WeChatAccount>(BASE_URL, data)
}

export const updateWechatAccount = (id: string, data: Partial<WeChatAccountPayload>) => {
  return http.put<WeChatAccount>(`${BASE_URL}/${encodeURIComponent(id)}`, data)
}

export const deleteWechatAccount = (id: string) => {
  return http.delete<{ id: string; deleted: boolean }>(`${BASE_URL}/${encodeURIComponent(id)}`)
}

export const setDefaultWechatAccount = (id: string) => {
  return http.post<WeChatAccount>(`${BASE_URL}/${encodeURIComponent(id)}/default`)
}
