<template>
  <div class="container">
    <h1>📲 文件传输站</h1>
    <p class="subtitle">{{ deviceName }} @ {{ ipAddress }}</p>

    <div class="section">
      <div class="section-title">📤 上传文件或文件夹</div>
      <div
        class="upload-area"
        :class="{ dragover: isDragOver }"
        @click.self="triggerFileInput('files')"
        @drop.prevent="handleDrop"
        @dragover.prevent="isDragOver = true"
        @dragleave="isDragOver = false"
      >
        <div style="font-size: 48px; margin-bottom: 10px;">📁</div>
        <p>拖拽文件到此处或点击下面按钮</p>
        <div class="upload-options">
          <button class="option-btn" @click="triggerFileInput('files')">📄 选择文件</button>
          <button class="option-btn folder-btn" @click="triggerFileInput('folder')">📂 选择文件夹</button>
        </div>
        
        <input
          ref="fileInputFiles"
          type="file"
          multiple
          class="hidden-input"
          @change="handleFileSelect"
        />
        <input
          ref="fileInputFolder"
          type="file"
          multiple
          directory
          webkitdirectory
          class="hidden-input"
          @change="handleFileSelect"
        />
        
        <div v-if="uploadingFiles > 0" class="upload-status">
          <span>正在上传: {{ uploadedCount }}/{{ uploadingFiles }} 个文件</span>
          <div class="progress-bar">
            <div class="progress-fill" :style="{ width: uploadProgress + '%' }"></div>
          </div>
        </div>
      </div>
    </div>

    <div class="section">
      <div class="section-title">📥 文件列表</div>
      <div class="stats-bar">
        <span>📄 <strong>{{ fileCount }}</strong> 个文件 | 📂 <strong>{{ folderCount }}</strong> 个文件夹</span>
        <span>总大小: <strong>{{ totalSizeFormatted }}</strong></span>
      </div>
      <div v-if="treeData.length === 0" class="empty-state">
        暂无文件，请上传
      </div>
      <ul v-else class="file-tree">
        <TreeItem
          v-for="item in treeData"
          :key="item.path"
          :item="item"
          :level="0"
          @download="downloadItem"
          @delete="deleteItem"
          @toggle="toggleExpand"
        />
      </ul>
    </div>

    <div class="toast" :class="toastClass" :style="{ opacity: toastShow ? 1 : 0, transform: toastShow ? 'translateX(-50%)' : 'translateX(-50%) translateY(100px)' }">
      {{ toastMessage }}
    </div>
  </div>
</template>

<script setup>
import { ref, onMounted, computed, reactive } from 'vue'
import TreeItem from './components/TreeItem.vue'

const items = ref([])
const expandedPaths = ref(new Set())
const isDragOver = ref(false)
const uploadProgress = ref(0)
const uploadingFiles = ref(0)
const uploadedCount = ref(0)
const deviceName = ref('LocalSend')
const ipAddress = ref('127.0.0.1:5000')

const toastShow = ref(false)
const toastMessage = ref('')
const toastType = ref('info')

const toastClass = computed(() => ({
  show: toastShow.value,
  success: toastType.value === 'success',
  error: toastType.value === 'error'
}))

const fileCount = computed(() => items.value.filter(i => !i.is_directory).length)
const folderCount = computed(() => items.value.filter(i => i.is_directory).length)

const totalSizeFormatted = computed(() => {
  const total = items.value.reduce((sum, i) => sum + (i.size || 0), 0)
  return formatSize(total)
})

const treeData = computed(() => {
  return buildTree(items.value)
})

function buildTree(items) {
  const map = new Map()
  const rootItems = []

  items.forEach(item => {
    const node = reactive({
      ...item,
      children: [],
      expanded: expandedPaths.value.has(item.path),
      icon: item.is_directory ? '📂' : getFileIcon(item.extension)
    })
    map.set(item.path, node)
  })

  items.forEach(item => {
    const node = map.get(item.path)
    const parentPath = getParentPath(item.path)
    
    if (parentPath && map.has(parentPath)) {
      map.get(parentPath).children.push(node)
    } else {
      rootItems.push(node)
    }
  })

  rootItems.sort((a, b) => {
    if (a.is_directory && !b.is_directory) return -1
    if (!a.is_directory && b.is_directory) return 1
    return a.name.localeCompare(b.name)
  })

  return rootItems
}

function getParentPath(path) {
  const parts = path.split('/')
  if (parts.length <= 1) return null
  return parts.slice(0, -1).join('/')
}

function toggleExpand(item) {
  const newSet = new Set(expandedPaths.value)
  if (item.expanded) {
    newSet.add(item.path)
  } else {
    newSet.delete(item.path)
  }
  expandedPaths.value = newSet
}

function showToast(message, type = 'info') {
  toastMessage.value = message
  toastType.value = type
  toastShow.value = true
  setTimeout(() => {
    toastShow.value = false
  }, 3000)
}

function formatSize(size) {
  if (size === 0) return '0 B'
  for (const unit of ['B', 'KB', 'MB', 'GB', 'TB']) {
    if (size < 1024.0) return `${size.toFixed(1)} ${unit}`
    size /= 1024.0
  }
  return `${size.toFixed(1)} PB`
}

function getFileIcon(ext) {
  const icons = {
    'jpg': '🖼️', 'jpeg': '🖼️', 'png': '🖼️', 'gif': '🖼️', 'webp': '🖼️', 'svg': '📐',
    'mp4': '🎬', 'mov': '🎬', 'avi': '🎬', 'mkv': '🎬', 'webm': '🎬',
    'mp3': '🎵', 'wav': '🎵', 'flac': '🎵', 'aac': '🎵',
    'pdf': '📄', 'doc': '📝', 'docx': '📝', 'txt': '📝', 'md': '📝',
    'zip': '📦', 'rar': '📦', '7z': '📦', 'tar': '📦', 'gz': '📦',
    'apk': '📱', 'ipa': '📱', 'exe': '💻', 'dmg': '💻',
    'py': '🐍', 'js': '📜', 'html': '🌐', 'css': '🎨',
    'json': '📋', 'xml': '📑', 'xlsx': '📊', 'xls': '📊',
    'pptx': '📈', 'ppt': '📈'
  }
  return icons[ext?.toLowerCase()] || '📄'
}

function triggerFileInput(type) {
  if (type === 'files') {
    const input = document.querySelector('.hidden-input[type="file"]:not([webkitdirectory])')
    if (input) {
      input.value = ''
      input.click()
    }
  } else if (type === 'folder') {
    const input = document.querySelector('.hidden-input[webkitdirectory]')
    if (input) {
      input.value = ''
      input.click()
    }
  }
}

function handleFileSelect(event) {
  const selectedFiles = Array.from(event.target.files)
  if (selectedFiles.length > 0) {
    uploadFiles(selectedFiles)
  }
}

function handleDrop(event) {
  isDragOver.value = false
  const droppedFiles = Array.from(event.dataTransfer.files)
  if (droppedFiles.length > 0) {
    uploadFiles(droppedFiles)
  }
}

async function uploadFiles(selectedFiles) {
  const totalFiles = selectedFiles.length
  uploadingFiles.value = totalFiles
  uploadedCount.value = 0
  uploadProgress.value = 0
  let successCount = 0
  let failCount = 0

  for (const file of selectedFiles) {
    const formData = new FormData()
    formData.append('file', file)
    
    if (file.webkitRelativePath) {
      formData.append('relativePath', file.webkitRelativePath)
    }

    try {
      const response = await fetch('/api/files/upload', {
        method: 'POST',
        body: formData
      })

      const result = await response.json()
      uploadedCount.value++
      
      if (result.success) {
        successCount++
      } else {
        failCount++
      }
      
      uploadProgress.value = Math.round((uploadedCount.value / totalFiles) * 100)
      
    } catch (error) {
      uploadedCount.value++
      failCount++
      uploadProgress.value = Math.round((uploadedCount.value / totalFiles) * 100)
    }
  }

  uploadingFiles.value = 0
  uploadProgress.value = 0

  if (successCount > 0 && failCount === 0) {
    showToast(`✅ 成功上传 ${successCount} 个文件!`, 'success')
  } else if (successCount > 0 && failCount > 0) {
    showToast(`⚠️ 成功 ${successCount} 个，失败 ${failCount} 个`, 'info')
  } else if (failCount > 0) {
    showToast('❌ 所有文件上传失败', 'error')
  }

  await loadItems()
}

async function loadItems() {
  try {
    const response = await fetch('/api/files/list')
    const result = await response.json()
    items.value = result.items || []
  } catch (error) {
    console.error('Failed to load items:', error)
  }
}

function downloadItem(item) {
  if (item.is_directory) {
    window.open(`/api/files/download-folder/${encodeURIComponent(item.path)}`, '_blank')
  } else {
    window.open(`/api/files/download/${encodeURIComponent(item.path)}`, '_blank')
  }
}

async function deleteItem(item) {
  const itemType = item.is_directory ? '文件夹' : '文件'
  const confirmed = window.confirm(`确定要删除 "${item.name}" 这个${itemType}吗？`)
  if (!confirmed) return

  try {
    const response = await fetch('/api/files/delete', {
      method: 'POST',
      headers: { 'Content-Type': 'application/json' },
      body: JSON.stringify({ path: item.path, is_directory: item.is_directory })
    })

    const result = await response.json()
    if (result.success) {
      showToast(`✅ 删除成功!`, 'success')
      await loadItems()
    } else {
      showToast('❌ ' + (result.error || '删除失败'), 'error')
    }
  } catch (error) {
    showToast('❌ 网络错误', 'error')
  }
}

function getLocalIP() {
  try {
    const hostname = window.location.hostname
    const port = window.location.port || '5000'
    return hostname === 'localhost' ? '127.0.0.1:' + port : hostname + ':' + port
  } catch {
    return '127.0.0.1:5000'
  }
}

onMounted(() => {
  ipAddress.value = getLocalIP()
  deviceName.value = 'LocalSend'
  loadItems()
})
</script>

<style>
* {
  margin: 0;
  padding: 0;
  box-sizing: border-box;
}

body {
  font-family: -apple-system, BlinkMacSystemFont, 'Segoe UI', Roboto, sans-serif;
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  min-height: 100vh;
  padding: 20px;
}

.container {
  max-width: 800px;
  margin: 0 auto;
  background: white;
  border-radius: 20px;
  padding: 30px;
  box-shadow: 0 20px 60px rgba(0, 0, 0, 0.3);
}

h1 {
  text-align: center;
  color: #333;
  margin-bottom: 10px;
}

.subtitle {
  text-align: center;
  color: #666;
  margin-bottom: 30px;
  font-size: 14px;
}

.section {
  margin-bottom: 30px;
}

.section-title {
  font-size: 18px;
  color: #667eea;
  margin-bottom: 15px;
  display: flex;
  align-items: center;
  gap: 8px;
}

.upload-area {
  border: 3px dashed #667eea;
  border-radius: 15px;
  padding: 40px;
  text-align: center;
  cursor: pointer;
  transition: all 0.3s;
  position: relative;
}

.upload-area:hover {
  background: #f8f9fa;
  border-color: #764ba2;
}

.upload-area.dragover {
  background: #e8ecff;
  border-color: #764ba2;
  transform: scale(1.02);
}

.upload-options {
  display: flex;
  justify-content: center;
  gap: 10px;
  margin-top: 15px;
}

.option-btn {
  background: linear-gradient(135deg, #667eea 0%, #764ba2 100%);
  color: white;
  border: none;
  padding: 10px 20px;
  border-radius: 20px;
  cursor: pointer;
  font-size: 14px;
  transition: transform 0.2s, box-shadow 0.2s;
}

.option-btn:hover {
  transform: translateY(-2px);
  box-shadow: 0 4px 12px rgba(102, 126, 234, 0.4);
}

.option-btn.folder-btn {
  background: linear-gradient(135deg, #f093fb 0%, #f5576c 100%);
}

.option-btn.folder-btn:hover {
  box-shadow: 0 4px 12px rgba(245, 87, 108, 0.4);
}

.hidden-input {
  display: none;
}

.upload-status {
  margin-top: 15px;
  font-size: 14px;
  color: #667eea;
}

.progress-bar {
  width: 100%;
  height: 6px;
  background: #e0e0e0;
  border-radius: 3px;
  margin-top: 8px;
  overflow: hidden;
}

.progress-fill {
  height: 100%;
  background: linear-gradient(90deg, #667eea, #764ba2);
  width: 0%;
  transition: width 0.3s ease;
  border-radius: 3px;
}

.file-tree {
  list-style: none;
  padding: 0;
  margin: 0;
}

.tree-row {
  display: flex;
  align-items: center;
  padding: 10px 12px;
  background: #f8f9fa;
  border-radius: 8px;
  margin-bottom: 4px;
  transition: background 0.2s;
  cursor: default;
}

.tree-row:hover {
  background: #e8ecff;
}

.tree-row.directory {
  background: #fff3e0;
}

.tree-row.directory:hover {
  background: #ffe0b2;
}

.expand-icon {
  width: 20px;
  height: 20px;
  display: inline-flex;
  align-items: center;
  justify-content: center;
  font-size: 12px;
  color: #666;
  cursor: pointer;
  user-select: none;
  margin-right: 8px;
}

.expand-icon.expandable {
  cursor: pointer;
  color: #667eea;
  font-size: 14px;
}

.expand-icon.expandable:hover {
  color: #764ba2;
}

.file-icon {
  font-size: 16px;
  margin-right: 8px;
}

.file-name {
  flex: 1;
  font-size: 14px;
  color: #333;
  word-break: break-all;
  margin-right: 10px;
}

.file-size {
  font-size: 12px;
  color: #666;
  margin-right: 10px;
  min-width: 70px;
  text-align: right;
}

.action-btn {
  border: none;
  background: none;
  cursor: pointer;
  padding: 5px 10px;
  border-radius: 10px;
  font-size: 14px;
  transition: background 0.2s;
  margin-left: 5px;
}

.action-btn:hover {
  background: rgba(0, 0, 0, 0.1);
}

.action-btn.download-btn:hover {
  background: rgba(102, 126, 234, 0.2);
}

.action-btn.delete-btn:hover {
  background: rgba(220, 53, 69, 0.2);
}

.tree-children {
  margin-left: 10px;
  padding-left: 0;
}

.tree-children ul {
  list-style: none;
  padding: 0;
  margin: 0;
}

.empty-state {
  text-align: center;
  padding: 40px;
  color: #999;
}

.stats-bar {
  display: flex;
  justify-content: space-between;
  align-items: center;
  margin-bottom: 15px;
  padding: 10px 15px;
  background: #f8f9fa;
  border-radius: 10px;
  color: #666;
  font-size: 14px;
}

.toast {
  position: fixed;
  bottom: 30px;
  left: 50%;
  background: #333;
  color: white;
  padding: 12px 24px;
  border-radius: 25px;
  transition: all 0.3s;
  z-index: 1000;
  font-size: 14px;
  box-shadow: 0 4px 12px rgba(0, 0, 0, 0.2);
}

.toast.success {
  background: #28a745;
}

.toast.error {
  background: #dc3545;
}
</style>
