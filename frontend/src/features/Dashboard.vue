<script setup>
import { computed } from "vue";
import { useWorkspace } from "../shared/store";
import { dateText, picture } from "../shared/api";
const store = useWorkspace();
// 所有统计源自同一份工作台快照。
const upcoming = computed(() =>
  store.contents
    .filter((item) => item.due && item.state !== "已手动发布")
    .sort((a, b) => a.due - b.due),
);
</script>
<template>
  <div class="summary">
    <section
      v-for="state in ['草稿', '待审核', '待发布', '已手动发布']"
      :key="state"
    >
      <el-button link @click="$router.push('/contents?state=' + state)"
        >{{ state }} →</el-button
      >
      <el-statistic
        :value="store.contents.filter((c) => c.state === state).length"
      />
    </section>
  </div>
  <section>
    <h2>发布待办</h2>
    <el-empty
      v-if="!upcoming.length"
      description="暂无待办，审核图文后可安排提醒"
    />
    <div v-for="item in upcoming" :key="item.id" class="line">
      <img class="thumb" :src="picture(item.draft)" />
      <strong style="flex: 1">{{ item.draft.topic }}</strong>
      <small>{{ dateText(item.due) }}</small>
      <el-button
        type="primary"
        link
        @click="$router.push('/contents?state=' + item.state)"
        >{{ item.state }} →</el-button
      >
    </div>
  </section>
  <section>
    <h2>定时生成</h2>
    <p v-if="!store.plans.some((p) => p.enabled === 1)">暂无运行中的计划</p>
    <p v-for="p in store.plans.filter((p) => p.enabled === 1)" :key="p.id">
      {{ p.draft.topic }} · {{ p.frequency }} · 下次 {{ dateText(p.due) }}
    </p>
  </section>
</template>
<style scoped>
.summary {
  display: grid;
  grid-template-columns: repeat(auto-fit, minmax(140px, 1fr));
  gap: 14px;
}
.el-statistic {
  margin-top: 10px;
  --el-statistic-content-font-size: 28px;
}
</style>
