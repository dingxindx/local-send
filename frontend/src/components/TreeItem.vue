<template>
  <li class="tree-item">
    <div 
      class="tree-row" 
      :class="{ directory: item.is_directory }"
      :style="{ paddingLeft: `${level * 20 + 15}px` }"
    >
      <span 
        class="expand-icon" 
        :class="{ expandable: item.is_directory && item.children.length > 0 }"
        @click.stop="toggleExpand"
      >
        {{ item.is_directory && item.children.length > 0 ? (item.expanded ? '▼' : '▶') : '•' }}
      </span>
      <span class="file-icon">{{ item.icon }}</span>
      <span class="file-name">{{ item.name }}</span>
      <span class="file-size">{{ item.size_formatted }}</span>
      <button class="action-btn download-btn" @click.stop="$emit('download', item)" :title="item.is_directory ? '下载文件夹' : '下载文件'">⬇️</button>
      <button class="action-btn delete-btn" @click.stop="$emit('delete', item)" title="删除">🗑️</button>
    </div>
    <div v-if="item.expanded && item.children.length > 0" class="tree-children">
      <ul>
        <TreeItem 
          v-for="child in item.children" 
          :key="child.path" 
          :item="child" 
          :level="level + 1"
          @download="$emit('download', $event)"
          @delete="$emit('delete', $event)"
          @toggle="$emit('toggle', $event)"
        />
      </ul>
    </div>
  </li>
</template>

<script setup>
const props = defineProps({
  item: {
    type: Object,
    required: true
  },
  level: {
    type: Number,
    default: 0
  }
})

defineEmits(['download', 'delete', 'toggle'])

function toggleExpand() {
  if (props.item.is_directory && props.item.children.length > 0) {
    props.item.expanded = !props.item.expanded
    emit('toggle', props.item)
  }
}
</script>
