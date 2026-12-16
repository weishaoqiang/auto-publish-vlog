<script>
import { ref } from "vue";
const trial = location.port === "18764";
const active = ref("");
</script>
<script setup>
import { ElMessage } from "element-plus";
import { api, dateText } from "../shared/api";
const props = defineProps({ item: Object, compact: Boolean });
const message = ref("");
async function prepare() {
  if (active.value) return;
  const row = props.item;
  active.value = row.id;
  message.value = "";
  const notice = ElMessage({
    message:
      "正在打开抖音并准备图文。如需登录，请在投稿窗口扫码，登录后将自动继续。",
    duration: 0,
    showClose: true,
  });
  try {
    message.value = await api.post(
      "/assistant/prepare/" +
        row.id +
        "?version=" +
        row.version +
        "&channel=" +
        (localStorage.getItem("douyinBrowser") === "msedge"
          ? "msedge"
          : "chrome"),
    );
    ElMessage({ message: message.value, duration: 11000, showClose: true });
  } catch (e) {
    message.value =
      e.response?.data?.detail || "请检查本地服务，或手动导出图文包。";
  } finally {
    notice.close();
    active.value = "";
  }
}
</script>
<template>
  <div :class="{ assist: !compact }">
    <p v-if="!compact">
      将图片、标题和正文上传到专用浏览器
      当前登录的抖音账号。扫码后自动继续，最后由你确认发布。
    </p>
    <el-button
      type="primary"
      :size="compact ? 'small' : 'default'"
      :disabled="!!active || trial"
      :loading="active === item.id"
      @click="prepare"
      >{{ active === item.id ? "准备中" : "一键投稿" }}</el-button
    >
    <template v-if="!compact">
      <p role="status" v-if="message">{{ message }}</p>
      <p>
        排期提醒为
        {{
          dateText(item.due)
        }}。定时发布请在抖音中设置，发布成功后回到列表标记已发布。
      </p>
    </template>
  </div>
</template>
<style scoped>
.assist {
  margin: 16px 0;
  padding: 16px;
  background: var(--el-fill-color-light);
  border-radius: 10px;
}
.assist p {
  line-height: 1.6;
  margin: 8px 0;
}
</style>
