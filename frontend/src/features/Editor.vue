<script setup>
import { reactive, ref, computed } from "vue";
import { useRoute, useRouter } from "vue-router";
import { ElMessage } from "element-plus";
import { MagicStick, Plus } from "@element-plus/icons-vue";
import { api, base, picture } from "../shared/api";
import { useWorkspace } from "../shared/store";
const store = useWorkspace(),
  router = useRouter(),
  route = useRoute();
// 编辑时独立复制快照，后台轮询不会覆盖未保存内容。
const current = store.contents.find((c) => c.id === route.query.id);
const draft = reactive(
  current
    ? JSON.parse(JSON.stringify(current.draft))
    : {
        topic: "",
        facts: "",
        style: "日常分享",
        template: "",
        title: "",
        body: "",
        images: [],
      },
);
const selected = ref(0),
  dialog = ref(""),
  busy = ref(false),
  due = ref(null),
  frequency = ref("单次");
const isPlan = computed(() => dialog.value === "定时生成");
function sample() {
  Object.assign(draft, {
    topic: "周末山野徒步",
    facts:
      "周六下午三点，山脚集合\n沿松林小径走到观景台\n带上水和薄外套，一起等日落",
    template: "",
  });
  generate();
}
function choose(item) {
  if (item.kind === "产品资料")
    Object.assign(draft, { topic: item.name, facts: item.body });
  else draft.template = item.body;
}
function attach(id) {
  if (draft.images.includes(id)) return;
  if (draft.images.length >= 9) return ElMessage.warning("最多添加 9 张");
  draft.images.push(id);
  selected.value = draft.images.length - 1;
}
async function upload({ file }) {
  const form = new FormData();
  form.append("file", file);
  attach(await api.post("/materials", form));
  await store.refresh();
}
function check() {
  if (draft.topic.trim()) return true;
  ElMessage.warning("请输入宣传主题");
}
async function generate() {
  if (check()) Object.assign(draft, await api.post("/generate", draft));
}
function open(name) {
  if (!check()) return;
  if (name === "审核并排期" && (!draft.title.trim() || !draft.body.trim()))
    return ElMessage.warning("请先生成或填写标题与正文");
  due.value = new Date(Date.now() + 3600000);
  dialog.value = name;
}
async function save(state) {
  if (!check() || busy.value) return;
  busy.value = true;
  try {
    const time = Math.floor(+due.value / 1000);
    if (isPlan.value)
      await store.save("/schedules", {
        draft,
        frequency: frequency.value,
        due: time,
      });
    else
      await store.save("/contents", {
        id: current?.id,
        version: current?.version,
        draft,
        state,
        due: state === "已排期" ? time : null,
      });
    router.push(isPlan.value ? "/tasks" : "/contents");
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <div class="editor">
    <section>
      <div class="line">
        <h2>创作素材</h2>
        <el-button text type="primary" @click="sample">填入示例</el-button>
        <el-dropdown v-if="store.catalog.length" @command="choose"
          ><el-button>引用资料</el-button
          ><template #dropdown
            ><el-dropdown-menu
              ><el-dropdown-item
                v-for="item in store.catalog"
                :command="item"
                :key="item.id"
                >{{ item.kind }} · {{ item.name }}</el-dropdown-item
              ></el-dropdown-menu
            ></template
          ></el-dropdown
        >
      </div>
      <label>宣传主题</label
      ><el-input
        v-model="draft.topic"
        maxlength="60"
        show-word-limit
        placeholder="例如：周末山野徒步"
      />
      <label>亮点与详情</label
      ><el-input
        type="textarea"
        :rows="3"
        v-model="draft.facts"
        placeholder="逐行输入时间、地点或产品亮点"
      />
      <label
        >配图 <small>{{ draft.images.length }} / 9</small></label
      >
      <div class="line">
        <img
          v-for="(id, i) in draft.images"
          :key="id"
          class="thumb"
          :class="{ chosen: i === selected }"
          :src="picture(draft, i)"
          @click="selected = i"
        />
        <el-upload
          multiple
          accept="image/jpeg,image/png,image/webp"
          :http-request="upload"
          :show-file-list="false"
          ><el-button class="upload" :icon="Plus"
            >上传图片</el-button
          ></el-upload
        >
        <el-button @click="dialog = '选择素材'">素材库</el-button>
        <template v-if="draft.images.length"
          ><el-button
            link
            @click="
              draft.images.unshift(...draft.images.splice(selected, 1));
              selected = 0;
            "
            >设为首图</el-button
          ><el-button
            link
            type="danger"
            @click="
              draft.images.splice(selected, 1);
              selected = 0;
            "
            >移除</el-button
          ></template
        >
        <small v-else>无配图时自动制作海报</small>
      </div>
      <el-divider />
      <div class="line">
        <h2>图文文案</h2>
        <el-select
          v-model="draft.style"
          style="width: 120px"
          @change="draft.template = ''"
          ><el-option
            v-for="s in ['日常分享', '活动邀约', '简洁介绍']"
            :key="s"
            :value="s"
        /></el-select>
        <el-button type="primary" plain :icon="MagicStick" @click="generate"
          >生成文案</el-button
        >
      </div>
      <el-tag v-if="draft.template" closable @close="draft.template = ''"
        >已引用自定义模板</el-tag
      >
      <label>标题</label
      ><el-input v-model="draft.title" placeholder="填写或生成标题" />
      <label>正文与话题</label
      ><el-input
        v-model="draft.body"
        type="textarea"
        :rows="4"
        placeholder="分享更多细节，添加 #话题"
      />
      <p v-if="current?.publication">保存修改将替换原排期</p>
      <div class="line actions">
        <el-button @click="save('草稿')">保存草稿</el-button
        ><el-button @click="open('定时生成')">定时生成</el-button
        ><el-button type="primary" @click="open('审核并排期')"
          >审核并排期</el-button
        >
      </div>
    </section>
    <section class="preview">
      <div class="line">
        <h2>抖音图文预览</h2>
        <small>{{
          draft.images.length
            ? selected + 1 + " / " + draft.images.length
            : "模板海报"
        }}</small>
      </div>
      <img class="cover" :src="picture(draft, selected)" alt="图文配图" />
      <h3>{{ draft.title || draft.topic || "图文标题" }}</h3>
      <p>{{ draft.body || "正文和话题将在这里显示" }}</p>
    </section>
  </div>
  <el-dialog
    :model-value="!!dialog"
    :title="dialog"
    width="min(520px,94%)"
    @close="dialog = ''"
  >
    <template v-if="dialog === '选择素材'">
      <el-empty v-if="!store.materials.length" description="请先上传图片" />
      <img
        v-for="m in store.materials"
        :key="m.id"
        :src="base + '/materials/' + m.id"
        class="thumb"
        :class="{ chosen: draft.images.includes(m.id) }"
        @click="attach(m.id)"
      />
    </template>
    <template v-else>
      <h3>{{ draft.topic }}</h3>
      <p v-if="isPlan">按当前资料与模板生成独立新稿，生成后进入待审核。</p>
      <p v-else>
        {{ draft.title }} ·
        {{
          draft.images.length || 1
        }}
        张图片<br />到点将在工作台提醒，请手动在抖音发布。
      </p>
      <el-radio-group v-if="isPlan" v-model="frequency"
        ><el-radio-button
          v-for="s in ['单次', '每天', '每周']"
          :key="s"
          :value="s"
      /></el-radio-group>
      <label>{{ isPlan ? "首次生成" : "发布提醒" }}时间（电脑本地时间）</label>
      <el-date-picker
        v-model="due"
        type="datetime"
        placeholder="选择日期和时间"
      />
      <div class="actions">
        <el-button type="primary" :loading="busy" @click="save('已排期')"
          >确认安排</el-button
        >
      </div>
    </template></el-dialog
  >
</template>
