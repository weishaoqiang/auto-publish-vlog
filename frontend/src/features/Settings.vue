<script setup>
import { ElMessageBox, ElMessage } from "element-plus";
import { useWorkspace } from "../shared/store";
import { api } from "../shared/api";
const store = useWorkspace();
async function backup() {
  const blob = await api.post("/backup", null, { responseType: "blob" });
  const link = document.createElement("a");
  link.href = URL.createObjectURL(blob);
  link.download = "拾光备份.zip";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 3000);
}
async function importOld({ file }) {
  let items;
  try {
    items = JSON.parse(await file.text());
    if (!Array.isArray(items)) throw Error();
  } catch {
    return ElMessage.error("请选择旧版导出的 JSON 文件");
  }
  await ElMessageBox.confirm(
    "共 " +
      items.length +
      " 条，已有记录会跳过。到期计划将立即补处理，确认导入？",
    "迁移旧版数据",
  );
  const count = await api.post("/import", items);
  await store.refresh();
  ElMessage.success("已导入 " + count + " 条");
}
</script>
<template>
  <section>
    <h2>本地工作台</h2>
    <p>生成方式　 本地文案模板与山景海报</p>
    <p>发布方式　 抖音手动投稿</p>
    <p>任务进程　 {{ store.worker ? "正常运行" : "未收到心跳，请重新启动" }}</p>
    <el-divider />
    <h2>数据管理</h2>
    <p>备份包含 SQLite 数据库与图片素材。旧版用户可先在原页面导出任务。</p>
    <div class="line">
      <el-button type="primary" @click="backup">下载备份</el-button
      ><el-upload
        accept=".json"
        :http-request="importOld"
        :show-file-list="false"
        ><el-button>导入旧版任务</el-button></el-upload
      >
    </div>
  </section>
</template>
