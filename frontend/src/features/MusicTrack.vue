<script setup>
import { computed, ref, watch, onMounted, onUnmounted } from "vue";
const props = defineProps(["edit", "url", "player", "clock"]);
const emit = defineEmits(["seek"]);
const e = computed(() => props.edit);
const length = ref(0),
  peaks = ref(""),
  error = ref("");
const round = (x) => Math.round(x * 100) / 100;
const clamp = (x, max) => Math.max(0, Math.min(max, round(x)));
const duration = computed(() =>
  Math.max(0.01, round(e.value.end - e.value.start)),
);
const end = computed(() => e.value.music_end ?? length.value);
const size = computed(() => round(end.value - e.value.music_start));
const room = computed(() => round(duration.value - e.value.music_at));
const span = computed(() =>
  e.value.music_loop ? room.value : Math.min(room.value, size.value),
);
const attack = computed(() => Math.min(span.value, e.value.fade_in));
const release = computed(() =>
  Math.min(
    span.value - attack.value,
    e.value.fade_out ?? Math.min(0.5, span.value / 3),
  ),
);
watch(
  [duration, e],
  () => {
    e.value.music_at = clamp(e.value.music_at, round(duration.value - 0.01));
  },
  { immediate: true },
);
let context, buffer, node, gain, origin;
const controller = new AbortController();
onMounted(async () => {
  try {
    const response = await fetch(props.url, { signal: controller.signal });
    if (!response.ok) throw Error();
    const decoded = await new OfflineAudioContext(2, 1, 22050).decodeAudioData(
      await response.arrayBuffer(),
    );
    if (controller.signal.aborted) return;
    buffer = decoded;
    length.value = Math.min(900, round(buffer.duration));
    const data = buffer.getChannelData(0);
    const bars = [];
    for (let i = 0; i < 500; i++) {
      let peak = 0;
      for (
        let j = Math.floor((i * data.length) / 500);
        j < ((i + 1) * data.length) / 500;
        j += 4
      )
        peak = Math.max(peak, Math.abs(data[j]));
      const h = Math.max(1, Math.sqrt(peak) * 24);
      bars.push("M" + i + " " + (25 - h) + "v" + 2 * h);
    }
    peaks.value = bars.join("");
    sync();
  } catch {
    error.value = "无法读取音乐，请重新上传或更换音频。";
  }
});
function stop() {
  if (node) {
    node.stop();
    node.disconnect();
    gain.disconnect();
    node = null;
  }
}
function sync() {
  const p = props.player,
    m = e.value;
  const t = (p?.currentTime ?? 0) - m.start - m.music_at;
  if (
    !p ||
    p.paused ||
    p.seeking ||
    p.readyState < 3 ||
    p.muted ||
    m.music_muted ||
    !buffer ||
    t < 0 ||
    t >= span.value ||
    size.value <= 0
  ) {
    stop();
    return;
  }
  context ??= new AudioContext();
  if (context.state === "suspended") context.resume();
  if (
    node &&
    Math.abs((context.currentTime - origin) * node.playbackRate.value - t) >
      0.06
  )
    stop();
  if (!node) {
    node = context.createBufferSource();
    gain = context.createGain();
    node.buffer = buffer;
    node.loop = m.music_loop;
    node.loopStart = m.music_start;
    node.loopEnd = end.value;
    node.playbackRate.value = p.playbackRate;
    node.connect(gain).connect(context.destination);
    origin = context.currentTime - t / p.playbackRate;
    node.start(0, m.music_start + (t % size.value), span.value - t);
  }
  const envelope = Math.min(
    1,
    attack.value ? t / attack.value : 1,
    release.value ? (span.value - t) / release.value : 1,
  );
  gain.gain.value = (m.music_volume / 100) * envelope;
}
watch(() => props.clock, sync);
watch(
  () => [
    e.value.music_start,
    end.value,
    e.value.music_at,
    e.value.music_loop,
    span.value,
    e.value.start,
  ],
  () => {
    stop();
    sync();
  },
);
watch(
  () => props.player,
  (p, _, cleanup) => {
    if (!p) return;
    const events = ["pause", "waiting", "seeking", "ended", "ratechange"];
    const resume = ["playing", "seeked", "volumechange"];
    events.forEach((k) => p.addEventListener(k, stop));
    resume.forEach((k) => p.addEventListener(k, sync));
    cleanup(() => {
      events.forEach((k) => p.removeEventListener(k, stop));
      resume.forEach((k) => p.removeEventListener(k, sync));
      stop();
    });
  },
  { immediate: true },
);
onUnmounted(() => {
  controller.abort();
  stop();
  context?.close();
});
function drag(event, kind) {
  const el = event.currentTarget;
  el.setPointerCapture(event.pointerId);
  const width = el.parentElement.clientWidth;
  const { music_start: a, music_at: at } = e.value,
    b = end.value;
  el.onpointermove = (ev) => {
    const delta = (ev.clientX - event.clientX) / width;
    if (kind === "at")
      e.value.music_at = clamp(
        at + delta * duration.value,
        round(duration.value - 0.01),
      );
    else if (kind === "start")
      e.value.music_start = clamp(a + delta * length.value, round(b - 0.01));
    else if (kind === "end")
      e.value.music_end = Math.max(
        round(a + 0.01),
        clamp(b + delta * length.value, length.value),
      );
    else {
      e.value.music_start = clamp(
        a + delta * length.value,
        round(length.value - b + a),
      );
      e.value.music_end = round(e.value.music_start + b - a);
    }
  };
  el.onlostpointercapture = () => {
    el.onpointermove = null;
  };
}
function field(key, val) {
  if (!Number.isFinite(val)) return;
  e.value[key] = round(val);
}
</script>
<template>
  <div v-if="!length">{{ error || "正在读取波形…" }}</div>
  <div v-else class="music">
    <header>
      原曲选段 · {{ size }} 秒 <span>全长 {{ length }} 秒</span>
    </header>
    <div class="wave">
      <svg viewBox="0 0 500 50" preserveAspectRatio="none">
        <path :d="peaks" stroke="#8593b4" />
      </svg>
      <div
        class="selection"
        :style="{
          left: (100 * edit.music_start) / length + '%',
          width: (100 * size) / length + '%',
        }"
        @pointerdown.stop="drag($event, 'move')"
      ></div>
      <b
        title="拖动起点"
        :style="{ left: (100 * edit.music_start) / length + '%' }"
        @pointerdown="drag($event, 'start')"
      ></b>
      <b
        title="拖动终点"
        :style="{ left: (100 * end) / length + '%' }"
        @pointerdown="drag($event, 'end')"
      ></b>
    </div>
    <div class="numbers">
      <label
        v-for="[key, title, value, min, max] in [
          ['music_start', '原曲起点', edit.music_start, 0, round(end - 0.01)],
          [
            'music_end',
            '原曲终点',
            end,
            round(edit.music_start + 0.01),
            length,
          ],
          ['music_at', '成片入场', edit.music_at, 0, round(duration - 0.01)],
        ]"
        :key="key"
        >{{ title }} (秒)
        <el-input-number
          size="small"
          :controls="false"
          :model-value="value"
          :precision="2"
          :min="min"
          :max="max"
          :value-on-clear="value"
          @change="field(key, $event)"
      /></label>
    </div>
    <header>
      成片配乐 · {{ edit.music_at }} – {{ round(edit.music_at + span) }} 秒<span
        >全长 {{ duration }} 秒</span
      >
    </header>
    <div
      class="lane"
      @click.self="
        emit(
          'seek',
          edit.start +
            ($event.offsetX / $event.currentTarget.clientWidth) * duration,
        )
      "
    >
      <div
        class="block"
        title="拖动调整入场时间"
        :style="{
          left: (100 * edit.music_at) / duration + '%',
          width: (100 * span) / duration + '%',
          opacity: edit.music_muted ? 0.45 : 1,
        }"
        @pointerdown="drag($event, 'at')"
      >
        ⠿ {{ span }} 秒
      </div>
      <i :style="{ left: (100 * (clock - edit.start)) / duration + '%' }"></i>
    </div>
    <small
      >拖动波形两端选段，拖动下方色块调整入场。超出成片的部分自动截断。</small
    >
    <div class="numbers">
      <label
        >淡入 (秒)<el-input-number
          size="small"
          :controls="false"
          :model-value="attack"
          :min="0"
          :max="span"
          :precision="2"
          :value-on-clear="0"
          @change="field('fade_in', $event)"
      /></label>
      <label
        >淡出 (秒)<el-input-number
          size="small"
          :controls="false"
          :model-value="release"
          :min="0"
          :max="Math.max(0, round(span - attack))"
          :precision="2"
          :value-on-clear="0"
          @change="field('fade_out', $event)"
      /></label>
      <el-button
        size="small"
        @click="
          emit('seek', edit.start + edit.music_at);
          player?.play();
        "
        >从入场试听</el-button
      >
    </div>
    <el-checkbox v-model="edit.music_loop">循环选段</el-checkbox>
    <el-checkbox v-model="edit.music_muted">配乐静音</el-checkbox>
  </div>
</template>
<style scoped>
.music {
  font-size: 13px;
  color: #47516b;
  margin: 14px 0;
}
header {
  display: flex;
  justify-content: space-between;
  margin: 12px 0 6px;
  font-weight: 600;
}
span,
small {
  font-weight: 400;
  color: #747d96;
}
.wave,
.lane {
  position: relative;
  height: 56px;
  background: #edf0f8;
  border-radius: 6px;
  margin: 6px 5px;
}
svg {
  width: 100%;
  height: 100%;
}
.selection,
.block,
b,
i {
  position: absolute;
  top: 0;
  bottom: 0;
  touch-action: none;
  user-select: none;
}
.selection,
.block {
  cursor: grab;
  background: #5956d632;
}
b {
  width: 10px;
  transform: translateX(-50%);
  border-radius: 4px;
  background: #5854cc;
  cursor: ew-resize;
}
.lane {
  height: 30px;
  overflow: hidden;
  cursor: pointer;
}
.block {
  background: #5754c9;
  color: white;
  white-space: nowrap;
  overflow: hidden;
  line-height: 30px;
  text-indent: 5px;
  border-radius: 5px;
  min-width: 5px;
}
i {
  width: 2px;
  background: #f48d47;
  pointer-events: none;
}
.numbers {
  display: grid;
  grid-template-columns: repeat(3, minmax(0, 1fr));
  gap: 8px;
  margin-top: 10px;
  align-items: end;
}
.music .el-input-number {
  width: 100%;
  margin-top: 4px;
}
</style>
