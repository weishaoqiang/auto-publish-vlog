<script setup>
import { ref, computed, onMounted, onUnmounted } from "vue";
import { useRoute } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { api, base, dateText } from "../shared/api";
import { useWorkspace } from "../shared/store";
const route = useRoute(),
  store = useWorkspace();
const states = ["全部", "待审核", "已排期", "待发布", "已发布"];
const tab = ref(route.query.state || "全部"),
  search = ref(""),
  rows = ref([]),
  selected = ref(null),
  busy = ref(""),
  message = ref(""),
  due = ref(null),
  later = ref(false),
  loaded = ref(false);
const trial = location.port === "18764";
const list = computed(() =>
  rows.value.filter(
    (r) =>
      (tab.value === "全部" || tab.value === r.state) &&
      [r.name, r.title, r.body, r.topics]
        .join(" ")
        .toLowerCase()
        .includes(search.value.trim().toLowerCase()),
  ),
);
const editable = computed(() => selected.value?.state === "待审核");
const movie = (r) => base + "/video/file/result/" + r.id;
const jpg = (r) =>
  base + "/video-posts/" + r.id + "/cover?version=" + r.version;
let timer,
  seq = 0;
async function refresh() {
  const n = ++seq;
  const data = await api.get("/video-posts");
  if (n !== seq) return;
  rows.value = data;
  loaded.value = true;
  const current = data.find((r) => r.id === selected.value?.id);
  if (current && !busy.value && current.version === selected.value.version)
    selected.value.state = current.state;
}
function open(row) {
  selected.value = { ...row };
  due.value = null;
  later.value = false;
  message.value = "";
}
onMounted(async () => {
  await refresh();
  if (route.query.id) {
    const row = rows.value.find((r) => r.id === route.query.id);
    if (row) open(row);
  }
  timer = setInterval(() => refresh().catch(() => {}), 10000);
});
onUnmounted(() => clearInterval(timer));
async function confirm(text, label) {
  return ElMessageBox.confirm(text, "视频运营", {
    confirmButtonText: label,
    cancelButtonText: "取消",
    type: "warning",
  }).then(
    () => true,
    () => false,
  );
}
async function change(action) {
  const r = selected.value;
  if (action === "approve") {
    if (!r.title.trim() || !r.body.trim())
      return ElMessage.warning("请填写标题和正文");
    if (later.value && !(due.value > Date.now()))
      return ElMessage.warning("请选择未来时间");
    if (
      !(await confirm(
        "已核对成片、封面和投稿文案？审核后只会在工作台提醒，不会自动上传。",
        "确认审核",
      ))
    )
      return;
  }
  if (
    action === "publish" &&
    !(await confirm(
      "请确认这条视频已经在抖音发布成功。此操作只记录结果，不能撤销。",
      "确认已发布",
    ))
  )
    return;
  if (
    action === "reset" &&
    !(await confirm(
      "请先确认抖音没有已发布或定时作品，并关闭上次投稿页。解除后可以再次上传，可能造成重复投稿。",
      "确认未发布并解锁",
    ))
  )
    return;
  if (
    action === "cancel" &&
    !(await confirm(
      "将退回待审核。此操作不会取消抖音平台的定时发布。",
      "撤销本地排期",
    ))
  )
    return;
  busy.value = "正在保存";
  try {
    selected.value = await api.post("/video-posts/" + r.id, {
      action,
      version: r.version,
      title: r.title,
      body: r.body,
      topics: r.topics,
      due:
        action === "approve" && later.value
          ? Math.floor(due.value / 1000)
          : null,
    });
    message.value = "";
    ElMessage.success(
      action === "save" ? "草稿已保存" : "已更新为" + selected.value.state,
    );
    await Promise.all([refresh(), store.refresh()]);
  } finally {
    busy.value = "";
  }
}
async function assist() {
  const row = selected.value;
  const channel =
    localStorage.getItem("douyinBrowser") === "msedge" ? "msedge" : "chrome";
  const url =
    "/assistant/video/" +
    row.id +
    "?version=" +
    row.version +
    "&channel=" +
    channel;
  busy.value = "请在抖音窗口底部核对账号，点击「账号正确，上传并存草稿」";
  message.value = "";
  try {
    const { token } = await api.post(url + "&in_browser=true");
    busy.value = "正在上传并等待平台处理，请勿切换账号";
    message.value = (
      await api.post(url + "&token=" + encodeURIComponent(token))
    ).message;
    ElMessage({ message: message.value, duration: 12000, showClose: true });
  } catch (err) {
    message.value =
      err.response?.data?.detail || "请检查抖音投稿页，避免重复上传";
  } finally {
    busy.value = "";
    await refresh();
    const current = rows.value.find((r) => r.id === row.id);
    if (current && selected.value?.id === row.id)
      selected.value = { ...current };
  }
}
async function copy() {
  const r = selected.value;
  try {
    await navigator.clipboard.writeText(
      [r.title, r.body, r.topics].filter(Boolean).join("\n"),
    );
    ElMessage.success("已复制投稿文案");
  } catch {
    ElMessage.warning("请选中文字手动复制");
  }
}
</script>
<template>
  <section class="panel">
    <div class="line">
      <h2>视频成品</h2>
      <el-input
        v-model="search"
        clearable
        placeholder="搜索标题、原片或话题"
        style="width: 240px"
      /><el-button @click="refresh">刷新</el-button
      ><el-button type="primary" @click="$router.push('/video')"
        >去创作</el-button
      >
    </div>
    <el-tabs v-model="tab"
      ><el-tab-pane
        v-for="s in states"
        :key="s"
        :name="s"
        :label="
          s + ' · ' + rows.filter((r) => s === '全部' || r.state === s).length
        "
    /></el-tabs>
    <el-empty
      v-if="!list.length"
      :description="
        !loaded
          ? '正在读取成片…'
          : rows.length
            ? '没有符合条件的成片'
            : '生成 MP4 后，成片会自动进入待审核列表'
      "
    />
    <div v-for="r in list" :key="r.id" class="post">
      <img
        :src="base + '/video/file/thumb/' + r.clip"
        alt="原片缩略图"
        loading="lazy"
      />
      <div class="info">
        <strong>{{ r.title || r.name }}</strong><small
          >{{ r.name }} ·
          {{ (r.settings.end - r.settings.start).toFixed(2) }} 秒 ·
          {{ r.settings.vertical ? "9:16" : "原比例" }}</small
        ><small>渲染于 {{ dateText(r.created) }}</small>
      </div>
      <div>
        <el-tag
          :type="
            { 待审核: 'info', 待发布: 'warning', 已发布: 'success' }[r.state] ||
            'primary'
          "
          >{{ r.state }}</el-tag><small v-if="r.published"
          >回填于 {{ dateText(r.published) }}</small
        ><small v-else-if="r.due">提醒于 {{ dateText(r.due) }}</small>
      </div>
      <el-button
        :type="r.state === '待审核' ? 'primary' : 'default'"
        @click="open(r)"
        >{{
          r.state === "待审核"
            ? "审核成片"
            : r.published
              ? "查看记录"
              : "查看与投稿"
        }}</el-button
      >
    </div>
  </section>
  <el-dialog
    :model-value="!!selected"
    @close="selected = null"
    width="min(980px,96vw)"
    :show-close="!busy"
    :close-on-click-modal="false"
    :close-on-press-escape="!busy"
    destroy-on-close
    title="成片与投稿"
  >
    <div v-if="selected" class="review">
      <div>
        <video :src="movie(selected)" controls preload="metadata" playsinline />
        <div class="assets">
          <el-image
            :src="jpg(selected)"
            fit="contain"
            :preview-src-list="[jpg(selected)]"
            preview-teleported
            ><template #error>封面生成失败，请检查源素材</template></el-image
          >
          <div>
            <strong>投稿封面</strong
            ><small>{{ selected.settings.cover?.title || "无封面文字" }}</small>
            <a :href="jpg(selected) + '&download=true'">下载 JPG</a> ·
            <a :href="movie(selected) + '?download=true'">下载 MP4</a>
          </div>
        </div>
        <details>
          <summary>源设置 · {{ selected.name }}</summary>
          <p>
            裁剪 {{ selected.settings.start }} – {{ selected.settings.end }} 秒
            · {{ selected.settings.vertical ? "9:16" : "原比例" }} · 原声
            {{ selected.settings.volume }}%
          </p>
          <p v-if="selected.settings.music">
            配乐入场 {{ selected.settings.music_at || 0 }} 秒 ·
            {{
              selected.settings.music_muted
                ? "已静音"
                : selected.settings.music_volume + "%"
            }}
          </p>
          <p v-for="(c, i) in selected.settings.captions" :key="i">
            {{ c.start }} – {{ c.end }} 秒　{{ c.text }}
          </p>
        </details>
      </div>
      <div>
        <div class="line">
          <el-tag>{{ selected.state }}</el-tag><span v-if="selected.due"
            >{{ selected.published ? "已回填" : "本地提醒" }}
            {{ dateText(selected.published || selected.due) }}</span
          ><el-button link type="primary" @click="copy">复制文案</el-button>
        </div>
        <el-form label-position="top" :disabled="!!busy">
          <el-form-item label="投稿标题"
            ><el-input
              v-model="selected.title"
              :readonly="!editable"
              maxlength="30"
              show-word-limit
          /></el-form-item>
          <el-form-item label="正文"
            ><el-input
              type="textarea"
              :rows="4"
              v-model="selected.body"
              :readonly="!editable"
              maxlength="1000"
              show-word-limit
          /></el-form-item>
          <el-form-item label="话题"
            ><el-input
              v-model="selected.topics"
              :readonly="!editable"
              maxlength="1000"
              placeholder="#话题 用空格分隔"
          /></el-form-item>
          <template v-if="editable">
            <el-radio-group v-model="later"
              ><el-radio :value="false">立即待发布</el-radio
              ><el-radio :value="true">定时提醒</el-radio></el-radio-group
            >
            <el-date-picker
              v-if="later"
              v-model="due"
              type="datetime"
              value-format="x"
              placeholder="选择北京时间"
            />
            <p>排期只在本机提醒。请核对画面、声音、封面和文案。</p>
            <el-button @click="change('save')">保存草稿</el-button
            ><el-button type="primary" @click="change('approve')">{{
              later ? "审核并排期" : "审核通过"
            }}</el-button>
          </template>
          <template v-else-if="!selected.published">
            <p>
              抖音的定时设置和最终发布由你确认。上传完成后，请在平台核对处理结果。
            </p>
            <el-alert
              v-if="selected.attempted"
              title="已有投稿尝试，请先核对原投稿页及作品状态。"
              type="warning"
              :closable="false"
            />
            <div class="line actions">
              <el-button v-if="selected.attempted" @click="change('reset')"
                >解除投稿锁</el-button
              >
              <template v-else
                ><el-button @click="change('cancel')">撤销排期</el-button
                ><el-button type="primary" :disabled="trial" @click="assist"
                  >上传到抖音草稿箱</el-button
                ></template
              >
              <el-button
                v-if="selected.state === '待发布'"
                type="success"
                plain
                @click="change('publish')"
                >标记已发布</el-button
              >
            </div></template
          >
        </el-form>
        <p v-if="busy || message">{{ busy || message }}</p>
      </div>
    </div>
  </el-dialog>
</template>
<style scoped>
h2 {
  margin-right: auto;
}
.post {
  display: grid;
  grid-template-columns: 108px minmax(0, 1fr) 190px auto;
  gap: 18px;
  align-items: center;
  padding: 18px 0;
  border-bottom: 1px solid #edf0f6;
}
.post img {
  width: 108px;
  height: 72px;
  object-fit: cover;
  border-radius: 8px;
}
small {
  display: block;
  color: #69758c;
  margin: 5px 0;
}
.info,
details,
.assets {
  overflow-wrap: anywhere;
}
.review {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(0, 1fr);
  gap: 26px;
}
video {
  width: 100%;
  max-height: 340px;
  background: #121625;
  border-radius: 10px;
  display: block;
}
.assets {
  display: flex;
  align-items: center;
  gap: 16px;
  margin: 14px 0;
}
.el-image {
  width: 122px;
  height: 110px;
  background: #f4f5fb;
  border-radius: 8px;
}
a {
  color: #5355d9;
  text-decoration: none;
}
summary {
  cursor: pointer;
}
.el-form {
  margin-top: 14px;
}
.actions {
  margin: 16px 0;
}
.actions .el-button {
  margin: 0;
}
@media (max-width: 820px) {
  .review {
    grid-template-columns: 1fr;
  }
  .post {
    grid-template-columns: 100px minmax(0, 1fr);
  }
}
</style>
