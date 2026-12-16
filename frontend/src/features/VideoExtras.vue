<script setup>
import { computed, ref, watch, onUnmounted } from "vue";
import { ElMessage, ElMessageBox } from "element-plus";
import { api, base } from "../shared/api";
import { useWorkspace } from "../shared/store";
const props = defineProps(["edit", "templates", "tracks", "clock", "player"]);
const emit = defineEmits(["refresh", "replace", "seek"]);
const store = useWorkspace();
const selected = ref(""),
  uploading = ref(false),
  making = ref(false),
  preview = ref(""),
  audio = ref(null);
const current = computed(() =>
  props.templates.find((t) => t.id === selected.value),
);
const duration = computed(() => props.edit.end - props.edit.start);
const track = computed(() =>
  props.tracks.find((t) => t.id === props.edit.music),
);
const round = (n) => Number(n.toFixed(2));
async function save(update) {
  const e = props.edit;
  if (e.captions.some((c) => !c.text.trim()))
    return ElMessage.warning("请先填写文字内容");
  const answer = await ElMessageBox.prompt(
    update
      ? "保存后将替换当前模板"
      : "把当前画幅、文字、音量、配乐和封面设置保存为模板",
    "保存视频模板",
    {
      inputValue: update ? current.value.name : "",
      inputPattern: /^.{1,40}$/,
      inputErrorMessage: "请输入 1 到 40 个字",
      confirmButtonText: "保存",
      cancelButtonText: "取消",
    },
  ).catch(() => null);
  if (!answer) return;
  selected.value = await api.post("/video/templates", {
    id: update ? selected.value : null,
    name: answer.value,
    settings: e,
  });
  emit("refresh");
  ElMessage.success("模板已保存");
}
async function remove() {
  const id = selected.value;
  if (
    !(await ElMessageBox.confirm(
      "删除此模板？已生成的视频会保留。",
      "删除模板",
      { type: "warning" },
    ).then(
      () => true,
      () => false,
    ))
  )
    return;
  await api.delete("/video/templates/" + id);
  selected.value = "";
  emit("refresh");
}
async function apply() {
  const e = props.edit,
    t = current.value.settings;
  if (!(duration.value > 0)) return ElMessage.warning("请先设置裁剪时间");
  if (
    !(await ElMessageBox.confirm(
      "将替换当前文字、画幅、配乐与封面设置，保留原片和裁剪范围。",
      "套用模板",
      { confirmButtonText: "套用", cancelButtonText: "取消" },
    ).then(
      () => true,
      () => false,
    ))
  )
    return;
  const ratio = duration.value / (t.end - t.start);
  const captions = t.captions.map((c) => ({
    ...c,
    start: round(c.start * ratio),
    end: round(c.end * ratio),
  }));
  if (captions.some((c) => c.end <= c.start))
    return ElMessage.warning("视频太短，无法容纳全部文字段落");
  const cover = {
    ...t.cover,
    time: Math.min(
      e.end - 0.01,
      Math.max(e.start, round(e.start + (t.cover.time - t.start) * ratio)),
    ),
  };
  if (cover.image && !store.materials.some((m) => m.id === cover.image)) {
    cover.image = "";
    ElMessage.warning("封面图片已移除，改用视频画面");
  }
  emit("replace", {
    ...t,
    clip: e.clip,
    start: e.start,
    end: e.end,
    captions,
    cover,
  });
}
async function upload({ file }) {
  if (file.size > 50 * 1024 ** 2)
    return ElMessage.warning("音频不能超过 50 MB");
  const target = props.edit;
  uploading.value = true;
  try {
    const form = new FormData();
    form.append("file", file);
    const id = await api.post("/video/tracks", form);
    emit("refresh");
    if (target === props.edit) target.music = id;
  } finally {
    uploading.value = false;
  }
}
function sync() {
  const a = audio.value,
    p = props.player;
  if (!a || !p || !a.duration) return;
  const t = Math.max(0, p.currentTime - props.edit.start) % a.duration;
  if (Math.abs(t - a.currentTime) > 0.3) a.currentTime = t;
  a.volume = props.edit.music_volume / 100;
  if (p.paused) a.pause();
  else if (a.paused) a.play().catch(() => {});
}
watch(() => [props.clock, props.edit.music_volume], sync);
watch(
  () => props.player,
  (p, _, cleanup) => {
    if (!p) return;
    for (const event of ["play", "pause", "seeked"])
      p.addEventListener(event, sync);
    cleanup(() => {
      for (const event of ["play", "pause", "seeked"])
        p.removeEventListener(event, sync);
    });
  },
  { immediate: true },
);
function clear() {
  if (preview.value) URL.revokeObjectURL(preview.value);
  preview.value = "";
}
onUnmounted(clear);
const payload = computed(() =>
  JSON.stringify({
    clip: props.edit.clip,
    cover: props.edit.cover,
    vertical: props.edit.vertical,
  }),
);
watch(payload, clear);
async function generate() {
  const request = payload.value;
  making.value = true;
  try {
    const response = await fetch(base + "/video/cover", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: request,
    });
    if (!response.ok) throw Error((await response.json()).detail);
    const blob = await response.blob();
    if (request === payload.value) {
      clear();
      preview.value = URL.createObjectURL(blob);
    }
  } catch (e) {
    ElMessage.error(e.message);
  } finally {
    making.value = false;
  }
}
function take() {
  const e = props.edit;
  e.cover.image = "";
  e.cover.time = Math.min(e.end - 0.01, Math.max(e.start, round(props.clock)));
  generate();
}
</script>
<template>
  <div class="extras">
    <el-divider />
    <h2>视频模板</h2>
    <div class="line">
      <el-select
        v-model="selected"
        placeholder="选择已存模板"
        style="width: 55%"
        clearable
        ><el-option
          v-for="t in templates"
          :key="t.id"
          :label="t.name"
          :value="t.id"
      /></el-select>
      <el-button type="primary" plain @click="apply" :disabled="!current"
        >套用</el-button
      >
    </div>
    <div class="line">
      <el-button link type="primary" @click="save(false)">另存为模板</el-button
      ><el-button v-if="current" link @click="save(true)">更新模板</el-button
      ><el-button v-if="current" link type="danger" @click="remove"
        >删除模板</el-button
      >
    </div>
    <small>套用时按成片时长缩放文字时间，保留当前裁剪范围。</small>
    <el-divider />
    <div class="line">
      <h2>背景音乐</h2>
      <el-upload
        :show-file-list="false"
        :http-request="upload"
        accept=".mp3,.m4a,.wav,.aac"
        ><el-button :loading="uploading" plain>上传音乐</el-button></el-upload
      >
    </div>
    <el-select
      v-model="edit.music"
      placeholder="不添加背景音乐"
      clearable
      :value-on-clear="''"
      ><el-option v-for="t in tracks" :key="t.id" :label="t.name" :value="t.id"
    /></el-select>
    <template v-if="track">
      <audio
        ref="audio"
        loop
        preload="auto"
        :src="base + '/video/tracks/' + track.id"
        @loadedmetadata="sync"
      ></audio>
      <div class="line">
        配乐音量<el-slider v-model="edit.music_volume" style="width: 52%" />{{
          edit.music_volume
        }}%
      </div>
    </template>
    <small
      >播放原片时同步试听。短音乐自动循环，导出时片尾淡出。仅上传有使用权的音频，最大
      50 MB。</small
    >
    <el-divider />
    <div class="line">
      <h2>封面制作</h2>
      <el-button plain @click="take" :loading="making">截取当前帧</el-button>
    </div>
    <el-select v-model="edit.cover.image" placeholder="使用视频画面"
      ><el-option label="使用视频画面" value="" /><el-option
        v-for="m in store.materials"
        :key="m.id"
        :value="m.id"
        :label="m.name"
        ><img
          :src="base + '/materials/' + m.id"
          alt=""
          style="height: 26px; vertical-align: middle; margin-right: 8px"
        />{{ m.name }}</el-option
      ></el-select
    >
    <div v-if="!edit.cover.image" class="line">
      原片时间<el-input-number
        size="small"
        :min="edit.start"
        :max="edit.end - 0.01"
        :precision="2"
        v-model="edit.cover.time"
        @change="emit('seek', edit.cover.time)"
      />
      秒
    </div>
    <el-input
      v-model="edit.cover.title"
      placeholder="封面标题（可留空）"
      maxlength="40"
      show-word-limit
    />
    <div class="line">
      <el-select style="width: 90px" v-model="edit.cover.position"
        ><el-option label="顶部" value="top" /><el-option
          label="居中"
          value="middle" /><el-option label="底部" value="bottom" /></el-select
      ><input
        type="color"
        v-model="edit.cover.color"
        aria-label="封面文字颜色"
      />字号<el-input-number
        size="small"
        v-model="edit.cover.size"
        :min="24"
        :max="120"
      />
    </div>
    <div class="line">
      <el-button :loading="making" @click="generate" type="primary" plain
        >预览封面</el-button
      ><a v-if="preview" :href="preview" download="拾光封面.jpg">下载 JPG</a>
    </div>
    <img v-if="preview" class="cover" :src="preview" alt="封面预览" />
    <small>封面单独导出，不改变视频首帧。</small>
  </div>
</template>
<style scoped>
.line {
  margin: 12px 0;
}
.extras > .el-select,
.extras > .el-input {
  margin: 6px 0;
}
small {
  display: block;
  margin-top: 9px;
  color: #646d83;
  line-height: 1.6;
}
.cover {
  display: block;
  width: 100%;
  max-height: 340px;
  object-fit: contain;
  background: #171928;
  border-radius: 10px;
}
a {
  color: #5355d9;
  text-decoration: none;
}
input[type="color"] {
  width: 32px;
  height: 30px;
  border: 1px solid #ddd;
  border-radius: 5px;
}
</style>
