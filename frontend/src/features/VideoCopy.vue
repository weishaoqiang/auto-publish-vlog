<script setup>
import { computed, ref, reactive, watch } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { api } from "../shared/api";
import { useWorkspace } from "../shared/store";
const props = defineProps(["edit", "duration"]);
const store = useWorkspace();
const products = computed(() =>
  store.catalog.filter((i) => i.kind === "产品资料"),
);
const open = ref(false),
  busy = ref(false),
  checking = ref(false),
  draft = ref(null),
  errors = ref([]),
  failure = ref("");
const key = "video-copy-" + props.edit.clip;
const cached = JSON.parse(localStorage.getItem(key) || "{}");
const form = reactive({
  business: "",
  shots: "",
  rules: "口语化，每个镜头一句短文案，只写已确认的事实。",
  banned: "全网最低，绝对，第一",
  limit: 200,
  ...cached.form,
});
draft.value = cached.draft ?? null;
const snapshot = ref(cached.snapshot ?? "");
function reuse() {
  const ai = JSON.parse(localStorage.getItem("aiBrief") || "{}");
  for (const k of ["business", "rules", "banned", "limit"])
    if (ai[k] != null) form[k] = ai[k];
}
if (!cached.form) reuse();
watch(
  [form, draft, snapshot],
  () =>
    localStorage.setItem(
      key,
      JSON.stringify({ form, draft: draft.value, snapshot: snapshot.value }),
    ),
  { deep: true },
);
const limits = computed(() => ({
  duration: props.duration,
  banned: form.banned,
  limit: form.limit,
}));
const timeline = computed(() =>
  JSON.stringify([
    props.edit.start,
    props.edit.end,
    props.edit.captions,
    props.edit.cover.title,
    props.edit.post_body,
    props.edit.post_topics,
  ]),
);
const stale = computed(() => snapshot.value !== timeline.value);
const lines = () =>
  props.edit.captions.map(({ start, end, text, position }) => ({
    start,
    end,
    text,
    position,
  }));
function manual() {
  const e = props.edit;
  draft.value = {
    captions: lines(),
    title: e.cover.title,
    body: e.post_body || "",
    tags: e.post_topics || "",
  };
  if (!draft.value.captions.length) add();
  snapshot.value = timeline.value;
  errors.value = [];
}
function add() {
  const list = draft.value.captions;
  const start = list.at(-1)?.end ?? 0;
  list.push({
    start: start >= props.duration ? 0 : start,
    end: Math.min(props.duration, start + 3),
    position: "bottom",
    text: "",
  });
}
async function confirm(text) {
  return ElMessageBox.confirm(text, "视频文案", {
    confirmButtonText: "确认替换",
    cancelButtonText: "取消",
  }).then(
    () => true,
    () => false,
  );
}
async function generate() {
  if (
    !form.business.trim() ||
    !form.rules.trim() ||
    !form.shots.trim() ||
    !form.limit
  )
    return ElMessage.warning("请填写商家资料、镜头描述、创作规则和字数上限");
  if (
    draft.value &&
    !(await confirm("生成成功后将替换待审核文案，已应用的时间轴保持不变。"))
  )
    return;
  const state = timeline.value;
  busy.value = true;
  failure.value = "";
  try {
    const { copy, issues } = await api.post("/video/copy/generate", {
      ...form,
      duration: props.duration,
      vertical: props.edit.vertical,
      template: lines(),
    });
    draft.value = {
      captions: copy.captions,
      title: copy.title,
      body: copy.body,
      tags: copy.topics.join(" "),
    };
    snapshot.value = state;
    errors.value = issues;
  } catch (err) {
    failure.value =
      err.response?.data?.detail ||
      "生成失败，已保留当前内容。可以手工填写或重试。";
  } finally {
    busy.value = false;
  }
}
async function apply() {
  const d = draft.value;
  if (!form.limit || d.captions.some((c) => c.start == null || c.end == null))
    return ElMessage.warning("请补齐时间和字数上限");
  const state = timeline.value;
  const { tags, ...data } = d;
  const copy = { ...data, topics: tags.trim().split(/\s+/).filter(Boolean) };
  const request = JSON.stringify({ draft: copy, limits: limits.value });
  checking.value = true;
  try {
    errors.value = await api.post("/video/copy/review", JSON.parse(request));
    if (errors.value.length) return;
    if (
      !(await confirm(
        "将替换当前分时文字、封面标题和投稿文案。保留裁剪、配乐和封面样式。",
      ))
    )
      return;
    if (
      state !== timeline.value ||
      request !== JSON.stringify({ draft: copy, limits: limits.value })
    )
      return ElMessage.warning("内容已变化，请重新检查");
    const e = props.edit;
    e.captions = copy.captions.map((c, i) => ({
      color: "#ffffff",
      animation: "none",
      size: 56,
      ...(e.captions[i] ?? e.captions[0]),
      ...c,
      text: c.text.trim(),
    }));
    e.cover.title = copy.title.trim();
    e.post_body = copy.body.trim();
    e.post_topics = copy.topics.join(" ");
    draft.value = null;
    open.value = false;
    ElMessage.success("文案已套用，可在时间轴预览");
  } catch {
    failure.value = "审核未完成，原稿已保留。";
  } finally {
    checking.value = false;
  }
}
async function copyPost() {
  try {
    await navigator.clipboard.writeText(
      [props.edit.post_body, props.edit.post_topics].filter(Boolean).join("\n"),
    );
    ElMessage.success("已复制投稿文案");
  } catch {
    ElMessage.warning("请选中文字手动复制");
  }
}
</script>
<template>
  <div class="copy-entry">
    <div class="head">
      <strong>视频文案</strong
      ><el-button
        type="primary"
        plain
        :disabled="!(duration >= 0.1)"
        @click="open = true"
        >{{
          busy ? "正在生成…" : draft ? "继续审核" : "AI 生成文案"
        }}</el-button
      >
    </div>
    <small>按镜头描述生成分时文字、封面标题、正文和话题。</small>
    <details :open="!!edit.post_body">
      <summary>投稿正文与话题</summary>
      <el-input
        type="textarea"
        :rows="3"
        v-model="edit.post_body"
        maxlength="1000"
        placeholder="可手动填写投稿正文"
      />
      <el-input
        v-model="edit.post_topics"
        maxlength="1000"
        placeholder="#话题 用空格分隔"
      />
      <el-button link type="primary" @click="copyPost"
        >复制正文和话题</el-button
      >
    </details>
  </div>
  <el-dialog
    v-model="open"
    title="视频文案"
    width="min(980px,96vw)"
    append-to-body
    :close-on-click-modal="false"
    :before-close="
      (done) => {
        if (busy || checking) ElMessage.warning('请等待本次操作完成');
        else done();
      }
    "
  >
    <div class="copy-grid">
      <section>
        <div class="head">
          <strong>创作要求</strong
          ><el-button
            link
            type="primary"
            @click="reuse"
            :disabled="busy || checking"
            >读取 AI 创作已保存要求</el-button
          >
        </div>
        <el-form label-position="top" :disabled="busy || checking">
          <el-form-item label="商家资料">
            <el-select
              v-if="products.length"
              placeholder="引用产品资料"
              @change="(v) => (form.business = v)"
              ><el-option
                v-for="p in products"
                :key="p.id"
                :label="p.name"
                :value="p.name + ' ' + p.body"
            /></el-select>
            <el-input
              v-model="form.business"
              type="textarea"
              :rows="2"
              maxlength="3000"
              placeholder="填写已确认的商家事实或产品特点"
          /></el-form-item>
          <el-form-item :label="'镜头描述 · 成片 ' + duration + ' 秒'"
            ><el-input
              type="textarea"
              :rows="4"
              maxlength="3000"
              v-model="form.shots"
              placeholder="按裁剪后的时间描述，例如 0–3 秒推开店门，3–8 秒展示制作过程，最后展示成品。"
          /></el-form-item>
          <el-form-item label="创作规则"
            ><el-input
              type="textarea"
              v-model="form.rules"
              maxlength="2500"
              :rows="2"
          /></el-form-item>
          <el-form-item label="禁用词（逗号分隔）"
            ><el-input v-model="form.banned" maxlength="500"
          /></el-form-item>
          正文含话题上限
          <el-input-number
            v-model="form.limit"
            :min="30"
            :max="1000"
            :precision="0"
            size="small"
          />
          字
        </el-form>
        <p>
          将上述资料、时长、画幅和当前
          {{ edit.captions.length }} 段文字及时间位置发送给
          Codex，使用账号额度。不上传视频、图片或音频。
        </p>
        <el-button
          type="primary"
          :loading="busy"
          :disabled="checking"
          @click="generate"
          >{{ draft ? "重新生成" : "生成待审核文案" }}</el-button
        >
        <el-button v-if="!draft" :disabled="busy" @click="manual"
          >手工填写</el-button
        >
      </section>
      <section>
        <strong>审核与修改</strong>
        <el-alert
          v-if="failure"
          :title="failure"
          type="warning"
          :closable="false"
        />
        <el-empty
          v-if="!draft"
          :description="
            busy
              ? 'Codex 正在生成，请保持窗口打开…'
              : '生成后在这里修改，确认前不会改动时间轴。'
          "
        />
        <template v-else>
          <el-alert
            v-if="stale"
            title="剪辑内容已变化，请重新核对时间和文案。"
            type="warning"
            :closable="false"
          />
          <el-form :disabled="busy || checking" label-position="top">
            <div class="segment" v-for="(c, i) in draft.captions" :key="i">
              <div class="timing">
                <span>{{ i + 1 }}</span>
                <el-input-number
                  size="small"
                  :controls="false"
                  v-model="c.start"
                  :precision="2"
                  aria-label="起点"
                />至
                <el-input-number
                  size="small"
                  :controls="false"
                  v-model="c.end"
                  :precision="2"
                  aria-label="终点"
                />秒
                <el-select size="small" v-model="c.position"
                  ><el-option
                    v-for="(name, id) in {
                      top: '顶部',
                      middle: '中间',
                      bottom: '底部',
                    }"
                    :key="id"
                    :value="id"
                    :label="name"
                /></el-select>
                <el-button
                  link
                  type="danger"
                  @click="draft.captions.splice(i, 1)"
                  >删除</el-button
                >
              </div>
              <el-input
                v-model="c.text"
                type="textarea"
                :autosize="{ minRows: 1 }"
                placeholder="分时文字，最多 80 字"
              />
            </div>
            <el-button
              link
              type="primary"
              :disabled="draft.captions.length >= 12"
              @click="add"
              >＋ 添加一段</el-button
            >
            <el-form-item label="封面标题"
              ><el-input v-model="draft.title"
            /></el-form-item>
            <el-form-item label="投稿正文"
              ><el-input v-model="draft.body" type="textarea" :rows="4"
            /></el-form-item>
            <el-form-item label="话题"
              ><el-input v-model="draft.tags" placeholder="#话题 用空格分隔"
            /></el-form-item>
          </el-form>
          <p>
            请核实事实与镜头时间。按段沿用现有文字样式，待审核稿仅保存在当前浏览器。
          </p>
          <el-alert
            v-if="errors.length"
            type="warning"
            :title="errors.join('；')"
            :closable="false"
          />
          <el-button
            type="primary"
            :disabled="busy"
            :loading="checking"
            @click="apply"
            >检查并套用到时间轴</el-button
          >
        </template>
      </section>
    </div>
  </el-dialog>
</template>
<style scoped>
.copy-entry {
  padding: 14px 0;
  border-block: 1px solid #e6e9f1;
  margin: 16px 0;
}
.head,
.timing {
  display: flex;
  align-items: center;
  justify-content: space-between;
  gap: 6px;
  margin-bottom: 8px;
}
.copy-grid {
  display: grid;
  grid-template-columns: 2fr 3fr;
  gap: 24px;
}
section {
  min-width: 0;
}
.copy-grid section:last-child {
  background: #f6f7fb;
  border-radius: 12px;
  padding: 16px;
  max-height: 68vh;
  overflow: auto;
}
.segment {
  background: white;
  border-radius: 8px;
  padding: 10px;
  margin: 10px 0;
}
.timing .el-input-number,
.timing .el-select {
  width: 22%;
  min-width: 0;
}
p,
small {
  color: #646c82;
  font-size: 13px;
  line-height: 1.6;
}
summary {
  cursor: pointer;
  margin: 10px 0;
}
.el-alert,
.el-textarea,
.copy-entry .el-input {
  margin-bottom: 8px;
}
@media (max-width: 760px) {
  .copy-grid {
    grid-template-columns: 1fr;
  }
  .timing {
    flex-wrap: wrap;
  }
  .copy-grid section:last-child {
    max-height: none;
  }
}
</style>
