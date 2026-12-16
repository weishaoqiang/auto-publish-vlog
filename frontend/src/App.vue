<script setup>
import { onMounted, onUnmounted, computed } from "vue";
import { useRouter } from "vue-router";
import { useWorkspace } from "./shared/store";
import { PictureFilled, Plus } from "@element-plus/icons-vue";
const trial = location.port === "18764";
const links = useRouter().options.routes;
const store = useWorkspace();
const due = computed(
  () => store.contents.filter((i) => i.state === "待发布").length,
);
let timer;
onMounted(() => {
  store.refresh();
  timer = setInterval(() => store.refresh(), 10000);
});
onUnmounted(() => clearInterval(timer));
</script>
<template>
  <div class="layout">
    <aside>
      <div class="brand">
        <el-icon><PictureFilled /></el-icon>拾光<el-tag v-if="trial"
          >试用</el-tag
        >
      </div>
      <el-menu router :default-active="$route.path">
        <el-menu-item v-for="link in links" :key="link.path" :index="link.path"
          ><el-icon><component :is="link.meta.icon" /></el-icon
          >{{ link.meta.title }}</el-menu-item
        >
      </el-menu>
      <div class="health">
        <i :class="{ online: store.worker }"></i
        >{{ store.worker ? "本地任务服务运行中" : "等待任务服务" }}
      </div>
    </aside>
    <main>
      <header>
        <h1>{{ $route.meta.title }}</h1>
        <el-button
          v-if="store.videoDue"
          type="warning"
          plain
          @click="$router.push('/video-posts?state=待发布')"
          >{{ store.videoDue }} 条视频待发布</el-button
        >
        <el-button text @click="$router.push('/contents?state=待发布')"
          >{{ due }} 条图文待发布</el-button
        ><el-button
          :icon="Plus"
          type="primary"
          @click="$router.push('/?new=' + Date.now())"
          >新建图文</el-button
        >
      </header>
      <el-alert
        v-if="trial"
        title="独立试用库 · 与正式工作台分开保存，不支持投稿。正式使用请重启原工作台。"
        :closable="false"
        style="margin-bottom: 16px"
      />
      <router-view v-if="store.loaded" :key="$route.fullPath" />
    </main>
  </div>
</template>
