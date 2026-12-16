<script setup>
import { ref, computed, reactive } from "vue";
import { ElMessage } from "element-plus";
import { useWorkspace } from "../shared/store";
import { api, base, dateText, picture } from "../shared/api";
const store = useWorkspace();
const defaults = {
  business: "",
  topic: "",
  rules:
    "像和附近的朋友聊天，先分享实用经验，结尾提一个问题。只使用已确认的事实，不编造价格、体验或评价。",
  banned: "全网最低，绝对，第一",
  limit: 200,
  web: false,
  images: [],
};
const form = reactive({
  ...defaults,
  ...JSON.parse(localStorage.getItem("aiBrief") || "{}"),
});
const mode = ref("立即"),
  due = ref(null),
  busy = ref(false);
const jobs = computed(() => store.aiJobs || []);
const products = computed(() =>
  store.catalog.filter((i) => i.kind === "产品资料"),
);
function save() {
  localStorage.setItem("aiBrief", JSON.stringify(form));
}
function example() {
  form.business = "自助洗车门店。暂无确认的价格和活动，只分享洗车知识。";
  form.topic = "第一次自助洗车，动手前先做什么？";
}
function choose(id) {
  const i = form.images.indexOf(id);
  if (i >= 0) form.images.splice(i, 1);
  else if (form.images.length < 9) form.images.push(id);
  else ElMessage.warning("最多选9张");
}
async function upload({ file }) {
  const body = new FormData();
  body.append("file", file);
  const id = await api.post("/materials", body);
  await store.refresh();
  choose(id);
}
async function submit() {
  if (!form.business.trim() || !form.topic.trim() || !form.rules.trim())
    return ElMessage.warning("请填写商家资料、选题和规则");
  if (mode.value !== "立即" && !due.value)
    return ElMessage.warning("请选择开始时间");
  busy.value = true;
  try {
    await api.post("/ai/jobs", {
      brief: form,
      due: mode.value === "立即" ? null : Math.floor(+due.value / 1000),
      daily: mode.value === "每天",
    });
    save();
    await store.refresh();
    ElMessage.success("创作任务已保存，结果会自动显示在创作记录中");
  } finally {
    busy.value = false;
  }
}
function reuse(job) {
  Object.assign(form, JSON.parse(JSON.stringify(job.brief)));
  mode.value = "立即";
  window.scrollTo({ top: 0, behavior: "smooth" });
}
</script>
<template>
  <div class="studio">
    <section>
      <div class="line">
        <h2>创作要求</h2>
        <el-button link type="primary" @click="example">填入洗车示例</el-button>
      </div>
      <label
        >商家资料
        <el-dropdown
          v-if="products.length"
          @command="(v) => (form.business = v)"
          ><el-button link type="primary">引用产品资料</el-button
          ><template #dropdown
            ><el-dropdown-menu
              ><el-dropdown-item
                v-for="p in products"
                :key="p.id"
                :command="p.name + ' ' + p.body"
                >{{ p.name }}</el-dropdown-item
              ></el-dropdown-menu
            ></template
          ></el-dropdown
        ></label
      >
      <el-input
        type="textarea"
        :rows="3"
        v-model="form.business"
        maxlength="3000"
        placeholder="门店、目标客群、有效优惠和限制条件"
      />
      <label>这篇想写什么</label
      ><el-input
        v-model="form.topic"
        maxlength="60"
        show-word-limit
        placeholder="填写具体主题，或让 AI 围绕业务自主选题"
      />
      <label>创作规则</label
      ><el-input
        type="textarea"
        v-model="form.rules"
        :rows="4"
        maxlength="2500"
      />
      <label>禁用词（逗号分隔）</label
      ><el-input v-model="form.banned" maxlength="500" />
      <div class="line opts">
        正文上限
        <el-input-number
          v-model="form.limit"
          :min="30"
          :max="1000"
          :step="10"
        />
        字 <el-switch v-model="form.web" active-text="联网查资料" />
      </div>
      <div class="line">
        <label>候选图片 · {{ form.images.length }} / 9</label
        ><el-upload
          :http-request="upload"
          accept="image/png,image/jpeg,image/webp"
          :show-file-list="false"
          multiple
          ><el-button link type="primary">上传图片</el-button></el-upload
        ><el-button link @click="form.images = []">清空选择</el-button>
      </div>
      <div class="pics">
        <button
          v-for="m in store.materials"
          :key="m.id"
          :title="m.name"
          :aria-pressed="form.images.includes(m.id)"
          @click="choose(m.id)"
        >
          <img :src="base + '/materials/' + m.id" :alt="m.name" /><b
            v-if="form.images.includes(m.id)"
            >✓</b
          >
        </button>
      </div>
      <small
        >AI
        从勾选的图片里挑选和排序。未选图时使用本地海报。联网仅查资料，不下载网络图片。</small
      >
      <el-divider />
      <div class="line">
        <el-radio-group v-model="mode"
          ><el-radio-button
            v-for="v in ['立即', '单次', '每天']"
            :key="v"
            :value="v"
            >{{ v }}</el-radio-button
          ></el-radio-group
        ><el-date-picker
          v-if="mode !== '立即'"
          v-model="due"
          type="datetime"
          placeholder="首次创作时间"
        />
      </div>
      <p>
        每次生成一篇待审核稿。资料、规则、选中图片和近期标题将交给本机登录的
        Codex 处理，消耗账号额度。每日计划沿用本次设置。
      </p>
      <div class="line">
        <el-button type="primary" :loading="busy" @click="submit">{{
          mode === "立即" ? "生成待审核稿" : "保存创作计划"
        }}</el-button
        ><el-button
          @click="
            save();
            ElMessage.success('已保存在当前浏览器');
          "
          >保存要求</el-button
        >
      </div>
    </section>
    <section>
      <h2>创作记录</h2>
      <el-alert
        v-if="!store.worker"
        title="后台未运行，请启动拾光后再创作"
        type="warning"
        :closable="false"
      />
      <el-empty
        v-if="!jobs.length"
        description="提交后，进度和图文预览会显示在这里"
      />
      <article v-for="j in jobs" :key="j.id">
        <div class="line">
          <el-tag :type="j.state === '失败' ? 'danger' : 'info'">{{
            j.content
              ? store.contents.find((c) => c.id === j.content)?.state || j.state
              : j.state
          }}</el-tag
          ><small>{{ j.daily ? "每天 · " : "" }}{{ dateText(j.due) }}</small>
        </div>
        <h3>{{ j.result?.title || j.brief.topic }}</h3>
        <p v-if="j.message" class="error">{{ j.message }}</p>
        <template v-if="j.result">
          <img
            v-for="n in j.result.picks"
            :key="n"
            class="thumb"
            :src="base + '/materials/' + j.brief.images[n - 1]"
          />
          <img
            v-if="!j.result.picks.length"
            class="thumb"
            :src="picture({ images: [], topic: j.brief.topic })"
          />
          <p class="copy">{{ j.result.body }}</p>
          <small>AI 自检 · {{ j.result.review }}</small>
          <div v-for="s in j.result.sources" :key="s.url">
            <a target="_blank" rel="noreferrer" :href="s.url">{{ s.name }} ↗</a>
          </div>
        </template>
        <details>
          <summary>查看本次要求</summary>
          <p class="copy">
            {{ j.brief.business }}<br />{{ j.brief.rules }}<br />禁用词
            {{ j.brief.banned || "无" }} · 最多 {{ j.brief.limit }} 字
          </p>
        </details>
        <div class="line">
          <el-button
            v-if="j.content"
            type="primary"
            link
            @click="$router.push('/?id=' + j.content)"
            >查看最新稿件</el-button
          ><el-button link @click="reuse(j)">复用要求</el-button
          ><el-button
            v-if="j.state === '待创作'"
            link
            type="danger"
            @click="store.save('/ai/jobs/' + j.id + '/cancel')"
            >取消计划</el-button
          >
        </div>
      </article>
    </section>
  </div>
</template>
<style scoped>
.studio {
  display: grid;
  grid-template-columns: 1.15fr 1fr;
  gap: 20px;
  align-items: start;
}
section {
  min-width: 0;
}
label {
  display: block;
  font-weight: 600;
  margin: 14px 0 6px;
}
.opts,
details {
  margin: 16px 0;
}
.pics {
  display: flex;
  flex-wrap: wrap;
  gap: 7px;
  max-height: 200px;
  overflow: auto;
  margin: 6px 0;
}
.pics button {
  position: relative;
  padding: 2px;
  border: 2px solid transparent;
  border-radius: 9px;
  background: white;
  cursor: pointer;
}
.pics button[aria-pressed="true"] {
  border-color: var(--el-color-primary);
}
.pics img {
  width: 68px;
  height: 78px;
  object-fit: cover;
  display: block;
  border-radius: 5px;
}
b {
  position: absolute;
  right: 3px;
  top: 3px;
  background: #5355d9;
  color: white;
  border-radius: 50%;
  width: 19px;
}
small,
summary {
  color: #60677c;
  font-size: 13px;
}
summary {
  cursor: pointer;
}
article {
  padding: 18px 0;
  border-top: 1px solid #e7e9f1;
  overflow-wrap: anywhere;
}
.error {
  color: #b33030;
}
.copy {
  white-space: pre-wrap;
}
@media (max-width: 1050px) {
  .studio {
    grid-template-columns: 1fr;
  }
}
</style>
