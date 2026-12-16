<script setup>
import { ref, computed, onMounted, onUnmounted, watch } from "vue";
import { ElMessage } from "element-plus";
import { VideoPlay, Upload, Download, Plus } from "@element-plus/icons-vue";
import { api, base, dateText } from "../shared/api";
import VideoExtras from "./VideoExtras.vue";
import VideoCopy from "./VideoCopy.vue";
const tracks = ref([]),
  templates = ref([]);
const clips = ref([]),
  jobs = ref([]),
  edit = ref(null),
  player = ref(null),
  clock = ref(0),
  uploading = ref(0),
  busy = ref(false),
  result = ref(""),
  broken = ref(false);
const source = computed(() =>
  clips.value.find((c) => c.id === edit.value?.clip),
);
const length = computed(() =>
  Number((edit.value.end - edit.value.start).toFixed(2)),
);
const relative = computed(() =>
  Number((clock.value - edit.value.start).toFixed(2)),
);
const shown = computed(() =>
  edit.value.captions.filter(
    (c) => relative.value >= c.start && relative.value < c.end,
  ),
);
const url = (kind, id) => base + "/video/file/" + kind + "/" + id;
const draftKey = (id) => "clip-edit-" + id;
function select(c, settings) {
  broken.value = false;
  const saved = localStorage.getItem(draftKey(c.id));
  edit.value = settings
    ? JSON.parse(JSON.stringify(settings))
    : saved
      ? JSON.parse(saved)
      : {
          clip: c.id,
          start: 0,
          end: c.duration,
          vertical: false,
          volume: 100,
          captions: [],
        };
  const e = edit.value;
  e.music ??= "";
  e.music_volume ??= 20;
  e.music_start ??= 0;
  e.music_at ??= 0;
  e.music_loop ??= true;
  e.music_muted ??= false;
  e.fade_in ??= 0;
  e.cover ??= {
    time: e.start,
    title: "",
    image: "",
    color: "#ffffff",
    position: "middle",
    size: 76,
  };
  for (const c of e.captions) c.animation ??= "none";
  clock.value = edit.value.start;
  if (player.value) {
    player.value.pause();
    if (player.value.readyState) seek(edit.value.start);
  }
}
watch(
  edit,
  (v) => {
    if (v) localStorage.setItem(draftKey(v.clip), JSON.stringify(v));
  },
  { deep: true },
);
const outdated = ref(false);
let revision = 0,
  timer;
async function refresh() {
  const seq = ++revision;
  const data = await api.get("/video").catch((e) => {
    if (e.response?.status === 404) outdated.value = true;
    return null;
  });
  if (!data) return;
  if (seq !== revision) return;
  clips.value = data.clips;
  jobs.value = data.jobs;
  tracks.value = data.tracks || [];
  templates.value = data.templates || [];
  if (!data.tracks) outdated.value = true;
  if (!edit.value && clips.value.length) select(clips.value[0]);
}
onMounted(async () => {
  timer = setInterval(() => {
    if (jobs.value.some((j) => ["渲染中", "排队中"].includes(j.state)))
      refresh();
  }, 3000);
  await refresh();
});
onUnmounted(() => clearInterval(timer));
async function upload({ file }) {
  if (file.size > 512 * 1024 ** 2)
    return ElMessage.warning("每个视频最多 512 MB");
  const form = new FormData();
  form.append("file", file);
  uploading.value++;
  try {
    const id = await api.post("/video/clips", form);
    await refresh();
    const c = clips.value.find((v) => v.id === id);
    if (c) select(c);
  } finally {
    uploading.value--;
  }
}
function seek(t) {
  if (player.value) player.value.currentTime = t;
  clock.value = t;
}
function update() {
  const p = player.value;
  if (!p) return;
  clock.value = p.currentTime;
  if (clock.value >= edit.value.end && !p.paused) {
    p.pause();
    seek(edit.value.start);
  }
}
let frame;
function stopPreview() {
  cancelAnimationFrame(frame);
}
onUnmounted(stopPreview);
function follow() {
  stopPreview();
  if (!player.value || player.value.paused) return;
  update();
  frame = requestAnimationFrame(follow);
}
function play() {
  follow();
  if (clock.value < edit.value.start || clock.value >= edit.value.end)
    seek(edit.value.start);
}
function add() {
  const list = edit.value.captions;
  const start = Math.max(
    0,
    relative.value >= length.value ? 0 : relative.value,
  );
  list.push({
    start,
    end: Math.min(length.value, start + 3),
    animation: "none",
    position: "bottom",
    color: "#ffffff",
    size: 56,
    text: "",
  });
}
watch(
  () => [edit.value?.start, edit.value?.end],
  () => {
    const e = edit.value;
    if (e && e.end > e.start)
      e.cover.time = Math.min(e.end - 0.01, Math.max(e.start, e.cover.time));
  },
);
function animated(c) {
  const f = Math.min(0.4, (c.end - c.start) / 3);
  const progress = Math.max(0, Math.min(1, (relative.value - c.start) / f));
  return {
    color: c.color,
    fontSize: c.size / 10.8 + "cqw",
    opacity:
      c.animation === "fade"
        ? Math.min(progress, (c.end - relative.value) / f)
        : 1,
    marginTop: c.animation === "rise" ? (1 - progress) ** 2 * 9 + "%" : 0,
  };
}
function restore(j) {
  select(
    clips.value.find((c) => c.id === j.clip),
    j.settings,
  );
  window.scrollTo({ top: 0, behavior: "smooth" });
}
async function render() {
  const e = edit.value;
  if (
    !length.value ||
    length.value < 0.1 ||
    e.start == null ||
    e.end > source.value.duration
  )
    return ElMessage.warning("请选择有效的裁剪范围");
  for (const [i, c] of e.captions.entries()) {
    if (
      !c.text.trim() ||
      c.start == null ||
      !(c.end > c.start) ||
      c.end > length.value ||
      !c.size
    )
      return ElMessage.warning("请检查第 " + (i + 1) + " 段文字和时间");
    if (
      e.captions
        .slice(0, i)
        .some(
          (o) =>
            o.position === c.position && o.end > c.start && o.start < c.end,
        )
    )
      return ElMessage.warning(
        "第 " + (i + 1) + " 段与同位置的文字重叠，请调整时间或位置",
      );
  }
  busy.value = true;
  try {
    await api.post("/video/renders", e);
    await refresh();
    ElMessage.success("已加入渲染队列，可在下方查看成品");
  } finally {
    busy.value = false;
  }
}
</script>
<template>
  <el-alert
    v-if="outdated"
    title="视频功能需要新版后台。请先保存投稿窗口中的内容，再停止并重新启动拾光。"
    type="warning"
    :closable="false"
  />
  <div v-else class="video-grid">
    <section class="library">
      <div class="line">
        <h2>视频素材 · {{ clips.length }}</h2>
        <el-upload
          :http-request="upload"
          :show-file-list="false"
          multiple
          accept=".mp4,.mov,.m4v"
          ><el-button type="primary" plain :icon="Upload" :loading="!!uploading"
            >上传视频</el-button
          ></el-upload
        >
      </div>
      <p>MP4 / MOV / M4V · 每段不超过 15 分钟、512 MB</p>
      <div class="strip">
        <button
          v-for="c in clips"
          :key="c.id"
          :class="{ picked: source?.id === c.id }"
          @click="select(c)"
          :title="c.name"
        >
          <img :src="url('thumb', c.id)" alt="" /><span
            ><strong>{{ c.name }}</strong
            ><small>{{ c.width }} × {{ c.height }} · {{ c.duration }} 秒</small
            ><small>{{ (c.bytes / 1048576).toFixed(1) }} MB</small></span
          >
        </button>
      </div>
    </section>
    <section class="screen">
      <div class="line">
        <h2>画面预览</h2>
        <small v-if="source">成片 {{ length }} 秒</small>
      </div>
      <div v-if="source" class="stage">
        <div
          class="frame"
          :style="{
            aspectRatio: edit.vertical
              ? '9/16'
              : source.width + '/' + source.height,
            width:
              'min(100%, ' +
              440 * (edit.vertical ? 9 / 16 : source.width / source.height) +
              'px)',
          }"
        >
          <video
            :key="source.id"
            ref="player"
            :src="url('original', source.id)"
            :poster="url('thumb', source.id)"
            :volume="edit.volume / 100"
            @timeupdate="update"
            @play="play"
            @pause="stopPreview"
            @loadedmetadata="seek(edit.start)"
            @error="broken = true"
            controls
            playsinline
          ></video>
          <div
            v-for="(c, i) in shown"
            :key="i"
            class="overlay"
            :class="c.position"
            :style="animated(c)"
          >
            {{ c.text }}
          </div>
        </div>
      </div>
      <el-empty v-else description="上传一段视频开始制作" :image-size="110" />
      <div class="timeline" v-if="source && length > 0">
        <div class="line">
          <strong>文字时间轴</strong
          ><small
            >{{ Math.min(length, Math.max(0, relative)).toFixed(2) }} /
            {{ length.toFixed(2) }} 秒</small
          >
        </div>
        <el-slider
          :model-value="Math.min(length, Math.max(0, relative))"
          :min="0"
          :max="length"
          :step="0.01"
          @input="(t) => seek(edit.start + t)"
          aria-label="成片播放位置"
        />
        <div
          class="lane"
          v-for="(label, position) in {
            top: '顶部',
            middle: '居中',
            bottom: '底部',
          }"
          :key="position"
        >
          <span>{{ label }}</span>
          <div class="rail">
            <button
              v-for="(c, i) in edit.captions.filter(
                (c) => c.position === position,
              )"
              :key="i"
              :style="{
                left: Math.min(100, (100 * c.start) / length) + '%',
                width:
                  Math.max(
                    0,
                    (100 * (Math.min(length, c.end) - c.start)) / length,
                  ) + '%',
              }"
              :title="c.text + ' · ' + c.start + '–' + c.end + ' 秒'"
              :class="{ lit: relative >= c.start && relative < c.end }"
              @click="seek(edit.start + c.start)"
            >
              {{ c.text || "文字" }}
            </button>
            <i
              :style="{
                left:
                  Math.min(100, Math.max(0, (relative / length) * 100)) + '%',
              }"
            ></i>
          </div>
        </div>
      </div>
      <p v-if="broken">浏览器无法播放这种编码，可先导出 MP4 再预览。</p>
      <p v-else-if="source">
        文字位置为示意，竖屏模糊背景与最终排版请查看成品。原片不会被修改。
      </p>
      <VideoExtras
        v-if="source"
        :key="source.id"
        :edit="edit"
        :templates="templates"
        :tracks="tracks"
        :clock="clock"
        :player="player"
        @refresh="refresh"
        @replace="select(source, $event)"
        @seek="seek"
      />
    </section>
    <section v-if="source" class="panel">
      <div class="line">
        <h2>剪辑设置</h2>
        <small>本机自动保存</small>
      </div>
      <div class="line">
        画幅
        <el-radio-group v-model="edit.vertical"
          ><el-radio-button :value="false">原比例</el-radio-button
          ><el-radio-button :value="true"
            >竖屏 9:16</el-radio-button
          ></el-radio-group
        >
      </div>
      <div class="line">
        原片裁剪
        <el-input-number
          size="small"
          v-model="edit.start"
          :min="0"
          :max="source.duration"
          :precision="2"
          @change="seek(edit.start)"
        />至<el-input-number
          size="small"
          v-model="edit.end"
          :max="source.duration"
          :min="0"
          :precision="2"
        />
        秒
      </div>
      <div class="line">
        原声音量 <el-slider style="width: 48%" v-model="edit.volume" />{{
          edit.volume
        }}%
      </div>
      <VideoCopy :key="source.id" :edit="edit" :duration="length" />
      <div class="line">
        <h2>分时文字</h2>
        <el-button
          plain
          type="primary"
          :icon="Plus"
          @click="add"
          :disabled="edit.captions.length >= 12"
          >添加文字</el-button
        >
      </div>
      <p>拖动播放进度后添加文字，起止秒数按裁剪后的成片计算。</p>
      <div v-for="(c, i) in edit.captions" :key="i" class="cue">
        <el-input
          type="textarea"
          :rows="2"
          placeholder="输入要叠加的文字"
          v-model="c.text"
          maxlength="80"
          show-word-limit
        />
        <div class="line">
          <el-input-number
            size="small"
            v-model="c.start"
            :min="0"
            :max="length"
            :precision="2"
          />至<el-input-number
            size="small"
            v-model="c.end"
            :min="0"
            :max="length"
            :precision="2"
          />
          秒
          <el-button link type="primary" @click="seek(edit.start + c.start)"
            >定位</el-button
          >
        </div>
        <div class="line">
          <el-select style="width: 115px" v-model="c.animation"
            ><el-option label="无动画" value="none" /><el-option
              label="淡入淡出"
              value="fade" /><el-option label="上滑进入" value="rise"
          /></el-select>
          <el-select style="width: 90px" v-model="c.position"
            ><el-option label="顶部" value="top" /><el-option
              label="居中"
              value="middle" /><el-option
              label="底部"
              value="bottom" /></el-select
          ><input type="color" aria-label="文字颜色" v-model="c.color" />字号
          <el-input-number
            size="small"
            v-model="c.size"
            :min="24"
            :max="96"
          /><el-button link type="danger" @click="edit.captions.splice(i, 1)"
            >移除</el-button
          >
        </div>
      </div>
      <el-button
        type="primary"
        :loading="busy"
        :icon="VideoPlay"
        @click="render"
        >生成 MP4</el-button
      >
    </section>
    <section class="history">
      <h2>渲染记录</h2>
      <p v-if="!jobs.length">生成后可在这里预览和下载 MP4。</p>
      <div v-for="j in jobs" :key="j.id" class="line record">
        <el-tag
          :type="j.message ? 'danger' : j.filename ? 'success' : 'info'"
          >{{ j.state }}</el-tag
        >
        <strong>{{ clips.find((c) => c.id === j.clip)?.name }}</strong><small
          >{{ j.settings.vertical ? "9:16" : "原比例" }} ·
          {{ j.settings.captions.length }} 段文字 ·
          {{ dateText(j.created) }}</small
        >
        <span v-if="j.message">{{ j.message }}</span><el-button
          link
          @click="restore(j)"
          >复用设置</el-button
        >
        <template v-if="j.filename"
          ><el-button
            link
            type="primary"
            @click="$router.push('/video-posts?id=' + j.id)"
            >运营审核</el-button
          ><el-button link type="primary" @click="result = j.id"
            >预览成品</el-button
          ><a :href="url('result', j.id) + '?download=true'"
            ><el-icon><Download /></el-icon> 下载 MP4</a
          ></template
        >
      </div>
    </section>
  </div>
  <el-dialog
    :model-value="!!result"
    title="成品预览"
    @close="result = ''"
    width="min(740px,95%)"
    ><video
      v-if="result"
      :src="url('result', result)"
      controls
      autoplay
      style="width: 100%; max-height: 65vh; background: #141722"
  /></el-dialog>
</template>
<style scoped>
.timeline {
  margin-top: 16px;
}
.timeline .line {
  justify-content: space-between;
  margin-bottom: 0;
}
.lane {
  display: flex;
  align-items: center;
  gap: 8px;
  margin: 5px 0;
  color: #69708b;
  font-size: 12px;
}
.rail {
  flex: 1;
  position: relative;
  background: #f0f1f7;
  border-radius: 5px;
  height: 24px;
  overflow: hidden;
}
.rail button {
  position: absolute;
  border: none;
  border-radius: 5px;
  height: 100%;
  cursor: pointer;
  color: #4246a1;
  background: #d9dcff;
  white-space: nowrap;
  text-overflow: ellipsis;
  overflow: hidden;
  padding: 0;
  font-size: 12px;
}
.rail button.lit,
.rail button:hover {
  background: #5355d9;
  color: white;
}
.rail i {
  position: absolute;
  top: 0;
  height: 100%;
  width: 2px;
  background: #fb9155;
  pointer-events: none;
}

.video-grid {
  display: grid;
  grid-template-columns: minmax(0, 1fr) minmax(400px, 1fr);
  gap: 16px;
  align-items: start;
}
section {
  margin: 0;
}
.library,
.history {
  grid-column: 1/-1;
}
.strip {
  display: flex;
  gap: 10px;
  overflow: auto;
}
.strip button {
  display: flex;
  align-items: center;
  gap: 12px;
  border: 1px solid #e4e6f1;
  border-radius: 10px;
  padding: 8px 14px 8px 8px;
  text-align: left;
  background: white;
  color: inherit;
  cursor: pointer;
}
.strip .picked {
  border-color: #5355d9;
  background: #f4f4ff;
}
.strip img {
  width: 66px;
  height: 66px;
  border-radius: 6px;
  object-fit: cover;
}
.strip strong,
small {
  display: block;
}
.strip strong {
  width: 145px;
  text-overflow: ellipsis;
  overflow: hidden;
  white-space: nowrap;
}
small,
p {
  color: #646d83;
  font-size: 13px;
}
.panel .line,
.screen .line {
  margin-bottom: 14px;
}
.stage {
  background: #171928;
  display: grid;
  place-items: center;
  min-height: 320px;
  border-radius: 12px;
  overflow: hidden;
}
.frame {
  position: relative;
  container-type: inline-size;
  background: black;
}
.frame video {
  width: 100%;
  height: 100%;
  display: block;
  position: absolute;
  object-fit: contain;
}
.overlay {
  position: absolute;
  left: 5%;
  width: 90%;
  pointer-events: none;
  text-align: center;
  font-weight: bold;
  line-height: 1.18;
  white-space: pre-wrap;
  overflow-wrap: anywhere;
  text-shadow: 0 1px 3px black;
  -webkit-text-stroke: 0.035em black;
  paint-order: stroke fill;
}
.top {
  top: 10%;
}
.middle {
  top: 50%;
  transform: translateY(-50%);
}
.bottom {
  bottom: 16%;
}
.cue {
  padding: 12px;
  background: #f5f6fb;
  border-radius: 10px;
  margin-bottom: 14px;
}
.cue .line {
  margin: 10px 0 0;
}
input[type="color"] {
  border: 1px solid #dde0ef;
  background: white;
  width: 34px;
  height: 32px;
  border-radius: 6px;
  cursor: pointer;
}
.record {
  padding: 14px 0;
  border-bottom: 1px solid #eee;
}
.record strong {
  overflow-wrap: anywhere;
}
.record a {
  color: #5355d9;
  text-decoration: none;
}
@media (max-width: 1050px) {
  .video-grid {
    grid-template-columns: 1fr;
  }
}
</style>
