<script setup>
import { ref } from "vue";
const channel = ref(
  localStorage.getItem("douyinBrowser") === "msedge" ? "msedge" : "chrome",
);
function saveBrowser(value) {
  localStorage.setItem("douyinBrowser", value);
  ElMessage.success("已保存，下次一键投稿时生效");
}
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
    <p>生成方式　 Codex（唯一已启用的模型）及本地模板</p>
    <p>发布方式　 抖音辅助投稿，最后由你确认发布</p>
    <p>任务进程　 {{ store.worker ? "正常运行" : "未收到心跳，请重新启动" }}</p>
    <el-divider />
    <h2>投稿浏览器</h2>
    <el-radio-group
      v-model="channel"
      @change="saveBrowser"
      aria-label="投稿浏览器"
    >
      <el-radio-button value="chrome">Google Chrome（默认）</el-radio-button>
      <el-radio-button value="msedge">Microsoft Edge</el-radio-button>
    </el-radio-group>
    <p>
      未安装 Chrome 时自动使用
      Edge。两个浏览器分别保存抖音登录状态，首次使用请扫码。
    </p>
    <p>选择保存在当前工作台浏览器中，不影响日常浏览窗口。</p>
    <el-divider />
    <h2>数据管理</h2>
    <p>
      备份包含
      数据库、图片、原始视频和导出的成品。旧版用户可先在原页面导出任务。
    </p>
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
