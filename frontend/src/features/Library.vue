<script setup>
import { ref, computed } from "vue";
import { useWorkspace } from "../shared/store";
import { api, base } from "../shared/api";
import { ElMessageBox } from "element-plus";
const store = useWorkspace(),
  tab = ref("图片素材"),
  search = ref(""),
  entry = ref(null);
const images = computed(() => tab.value === "图片素材");
const items = computed(() =>
  (images.value
    ? store.materials
    : store.catalog.filter((m) => m.kind === tab.value)
  ).filter((m) => m.name.includes(search.value)),
);
async function upload({ file }) {
  const form = new FormData();
  form.append("file", file);
  await store.save("/materials", form);
}
async function remove(item) {
  await ElMessageBox.confirm("确认删除「" + item.name + "」？", "删除资料");
  await api.delete((images.value ? "/materials/" : "/catalog/") + item.id);
  await store.refresh();
}
async function save() {
  await store.save("/catalog", entry.value);
  entry.value = null;
}
</script>
<template>
  <section>
    <el-tabs v-model="tab"
      ><el-tab-pane
        v-for="name in ['图片素材', '产品资料', '文案模板']"
        :label="name"
        :name="name"
        :key="name"
    /></el-tabs>
    <div class="line">
      <el-input
        style="width: 210px"
        v-model="search"
        clearable
        placeholder="搜索名称"
      />
      <el-upload
        v-if="images"
        multiple
        accept="image/png,image/jpeg,image/webp"
        :http-request="upload"
        :show-file-list="false"
        ><el-button type="primary">上传图片</el-button></el-upload
      >
      <el-button
        v-else
        type="primary"
        @click="entry = { name: '', body: '', kind: tab }"
        >新增{{ tab }}</el-button
      >
    </div>
    <el-empty v-if="!items.length" description="暂无匹配的资料" />
    <div class="tiles">
      <div class="tile" v-for="item in items" :key="item.id">
        <el-image
          v-if="images"
          :src="base + '/materials/' + item.id"
          :preview-src-list="[base + '/materials/' + item.id]"
          fit="cover"
        />
        <h4>{{ item.name }}</h4>
        <p>{{ item.body }}</p>
        <el-button link v-if="!images" @click="entry = { ...item }"
          >编辑</el-button
        >
        <el-button link type="danger" @click="remove(item)">删除</el-button>
      </div>
    </div>
  </section>
  <el-dialog :model-value="!!entry" @close="entry = null" :title="tab"
    ><template v-if="entry">
      <label>名称</label><el-input v-model="entry.name" maxlength="60" />
      <label>{{
        tab === "文案模板" ? "模板内容，可插入 {主题} 和 {亮点}" : "产品亮点"
      }}</label><el-input
        type="textarea"
        :rows="5"
        maxlength="4000"
        v-model="entry.body"
      />
      <el-button class="actions" @click="save" type="primary"
        >保存</el-button
      ></template
    ></el-dialog
  >
</template>
