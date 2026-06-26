<template>
  <div class="wechat-mp-management">
    <a-page-header
      title="公众号发布账号"
      subtitle="维护用于草稿箱同步和群发的公众号 AppID / AppSecret"
      :show-back="true"
      @back="router.go(-1)"
    />

    <a-card :bordered="false" class="account-card">
      <div class="toolbar">
        <a-input-search
          v-model="keyword"
          placeholder="搜索账号名称或 AppID"
          allow-clear
          class="search-input"
          @search="reloadFromFirstPage"
          @clear="reloadFromFirstPage"
        />
        <a-space>
          <a-button @click="loadAccounts" :loading="loading">刷新</a-button>
          <a-button type="primary" @click="openCreate">新增发布账号</a-button>
        </a-space>
      </div>

      <a-alert type="info" class="page-tip">
        AppSecret 仅在新增或编辑时提交，列表和编辑态不会回显已保存的 Secret。
      </a-alert>

      <a-table
        row-key="id"
        :columns="columns"
        :data="accounts"
        :loading="loading"
        :pagination="pagination"
        @page-change="handlePageChange"
      >
        <template #nameCell="{ record }">
          <a-space direction="vertical" size="mini">
            <a-space size="small">
              <strong>{{ accountName(record) || '-' }}</strong>
              <a-tag v-if="isDefaultAccount(record)" color="arcoblue" size="small">默认</a-tag>
            </a-space>
            <span class="muted">{{ record.remark || '无备注' }}</span>
          </a-space>
        </template>

        <template #appIdCell="{ record }">
          <span>{{ maskWechatAppId(accountAppId(record)) }}</span>
        </template>

        <template #secretCell="{ record }">
          <a-tag :color="hasSecret(record) ? 'green' : 'orange'">
            {{ hasSecret(record) ? '已配置' : '未设置' }}
          </a-tag>
        </template>

        <template #statusCell="{ record }">
          <a-tag :color="isWechatAccountEnabled(record) ? 'green' : 'red'">
            {{ isWechatAccountEnabled(record) ? '启用' : '停用' }}
          </a-tag>
        </template>

        <template #action="{ record }">
          <a-space>
            <a-button size="mini" @click="openEdit(record)">编辑</a-button>
            <a-button
              size="mini"
              type="outline"
              :disabled="isDefaultAccount(record) || !recordId(record)"
              @click="markDefault(record)"
            >
              设为默认
            </a-button>
            <a-button size="mini" status="danger" :disabled="!recordId(record)" @click="removeAccount(record)">
              删除
            </a-button>
          </a-space>
        </template>
      </a-table>
    </a-card>

    <a-modal
      v-model:visible="formVisible"
      :title="editingId ? '编辑发布账号' : '新增发布账号'"
      width="640px"
      :on-before-ok="submitAccount"
      @cancel="closeForm"
    >
      <a-form ref="formRef" :model="form" :rules="rules" layout="vertical">
        <a-form-item label="账号名称" field="account_name" required>
          <a-input v-model="form.account_name" placeholder="例如：品牌服务号" allow-clear />
        </a-form-item>
        <a-form-item label="AppID" field="app_id" required>
          <a-input v-model="form.app_id" placeholder="wx..." allow-clear />
        </a-form-item>
        <a-form-item :label="editingId ? 'AppSecret（留空不修改）' : 'AppSecret'" field="app_secret">
          <a-input-password
            v-model="form.app_secret"
            :placeholder="editingId ? '留空表示继续使用已保存 Secret' : '请输入 AppSecret'"
            allow-clear
          />
          <div class="muted form-help">Secret 不会从服务端回显；如需更换，请重新输入后保存。</div>
        </a-form-item>
        <a-form-item label="备注">
          <a-textarea v-model="form.remark" :auto-size="{ minRows: 2, maxRows: 4 }" placeholder="用于区分发布场景" />
        </a-form-item>
        <a-row :gutter="16">
          <a-col :span="12">
            <a-form-item label="启用状态">
              <a-switch v-model="form.enabled" checked-text="启用" unchecked-text="停用" />
            </a-form-item>
          </a-col>
          <a-col :span="12">
            <a-form-item label="默认账号">
              <a-switch v-model="form.is_default" checked-text="默认" unchecked-text="普通" />
            </a-form-item>
          </a-col>
        </a-row>
      </a-form>
    </a-modal>
  </div>
</template>

<script setup lang="ts">
import { computed, onMounted, reactive, ref } from 'vue'
import { useRouter } from 'vue-router'
import { Message, Modal } from '@arco-design/web-vue'
import {
  createWechatAccount,
  deleteWechatAccount,
  getWechatAccountAppId,
  getWechatAccountId,
  getWechatAccountName,
  getWechatAccountTotal,
  isWechatAccountEnabled,
  listWechatAccounts,
  maskWechatAppId,
  normalizeWechatAccountList,
  setDefaultWechatAccount,
  updateWechatAccount,
  type WeChatAccount,
} from '@/api/wechatAccounts'

const router = useRouter()
const formRef = ref()
const loading = ref(false)
const formVisible = ref(false)
const editingId = ref('')
const keyword = ref('')
const accounts = ref<WeChatAccount[]>([])

const pagination = reactive({
  current: 1,
  pageSize: 10,
  total: 0,
})

const form = reactive({
  account_name: '',
  app_id: '',
  app_secret: '',
  remark: '',
  enabled: true,
  is_default: false,
})

const columns = [
  { title: '账号', slotName: 'nameCell', width: 260 },
  { title: 'AppID', slotName: 'appIdCell', width: 180 },
  { title: 'Secret', slotName: 'secretCell', width: 120 },
  { title: '状态', slotName: 'statusCell', width: 100 },
  { title: '更新时间', dataIndex: 'updated_at', width: 180 },
  { title: '操作', slotName: 'action', width: 230 },
]

const rules = computed(() => ({
  account_name: [{ required: true, message: '请输入账号名称' }],
  app_id: [{ required: true, message: '请输入 AppID' }],
}))

const recordId = (record: WeChatAccount) => getWechatAccountId(record)
const accountName = (record: WeChatAccount) => getWechatAccountName(record)
const accountAppId = (record: WeChatAccount) => getWechatAccountAppId(record)
const isDefaultAccount = (record: WeChatAccount) => !!record.is_default || !!record.default
const hasSecret = (record: WeChatAccount) => !!record.app_secret_set || !!record.secret_set

const resetForm = () => {
  editingId.value = ''
  form.account_name = ''
  form.app_id = ''
  form.app_secret = ''
  form.remark = ''
  form.enabled = true
  form.is_default = accounts.value.length === 0
}

const loadAccounts = async () => {
  loading.value = true
  try {
    const res = await listWechatAccounts({
      page: pagination.current - 1,
      pageSize: pagination.pageSize,
      keyword: keyword.value.trim(),
    })
    const list = normalizeWechatAccountList(res)
    accounts.value = list
    pagination.total = getWechatAccountTotal(res, list.length)
  } catch (error: any) {
    Message.error(String(error || '获取发布账号失败'))
  } finally {
    loading.value = false
  }
}

const reloadFromFirstPage = () => {
  pagination.current = 1
  loadAccounts()
}

const openCreate = () => {
  resetForm()
  formVisible.value = true
}

const openEdit = (record: WeChatAccount) => {
  editingId.value = recordId(record)
  form.account_name = accountName(record)
  form.app_id = accountAppId(record)
  form.app_secret = ''
  form.remark = String(record.remark || '')
  form.enabled = isWechatAccountEnabled(record)
  form.is_default = isDefaultAccount(record)
  formVisible.value = true
}

const closeForm = () => {
  formVisible.value = false
  resetForm()
}

const submitAccount = async () => {
  try {
    await formRef.value?.validate()
  } catch {
    return false
  }
  if (!editingId.value && !form.app_secret.trim()) {
    Message.warning('新增发布账号需要填写 AppSecret')
    return false
  }
  const payload = {
    account_name: form.account_name.trim(),
    app_id: form.app_id.trim(),
    remark: form.remark.trim(),
    status: form.enabled ? 1 : 0,
    is_default: form.is_default,
    ...(form.app_secret.trim() ? { app_secret: form.app_secret.trim() } : {}),
  }
  try {
    if (editingId.value) {
      await updateWechatAccount(editingId.value, payload)
      Message.success('发布账号已更新')
    } else {
      await createWechatAccount(payload)
      Message.success('发布账号已新增')
    }
    closeForm()
    await loadAccounts()
    return true
  } catch (error: any) {
    Message.error(String(error || '保存发布账号失败'))
    return false
  }
}

const markDefault = async (record: WeChatAccount) => {
  const id = recordId(record)
  if (!id) return
  try {
    await setDefaultWechatAccount(id)
    Message.success('默认发布账号已更新')
    await loadAccounts()
  } catch (error: any) {
    Message.error(String(error || '设置默认账号失败'))
  }
}

const removeAccount = (record: WeChatAccount) => {
  const id = recordId(record)
  if (!id) return
  Modal.warning({
    title: '删除发布账号',
    content: `确认删除「${accountName(record) || maskWechatAppId(accountAppId(record))}」？删除后相关任务需要重新选择目标账号。`,
    hideCancel: false,
    onOk: async () => {
      await deleteWechatAccount(id)
      Message.success('发布账号已删除')
      await loadAccounts()
    },
  })
}

const handlePageChange = (page: number) => {
  pagination.current = page
  loadAccounts()
}

onMounted(loadAccounts)
</script>

<style scoped>
.wechat-mp-management {
  padding: 20px;
  max-width: 1100px;
  margin: 0 auto;
}

.account-card {
  border-radius: 8px;
}

.toolbar {
  display: flex;
  justify-content: space-between;
  gap: 12px;
  flex-wrap: wrap;
  margin-bottom: 12px;
}

.search-input {
  width: min(360px, 100%);
}

.page-tip {
  margin-bottom: 12px;
}

.muted {
  color: var(--color-text-3);
  font-size: 12px;
}

.form-help {
  margin-top: 6px;
}
</style>
