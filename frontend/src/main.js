import { createApp } from "vue";
import { createPinia } from "pinia";
import { createRouter, createWebHashHistory } from "vue-router";
import ElementPlus from "element-plus";
import zhCn from "element-plus/es/locale/lang/zh-cn";
import "element-plus/dist/index.css";
import "./style.css";
import App from "./App.vue";
import Editor from "./features/Editor.vue";
import Dashboard from "./features/Dashboard.vue";
import { DataBoard } from "@element-plus/icons-vue";
import Library from "./features/Library.vue";
import Contents from "./features/Contents.vue";
import Tasks from "./features/Tasks.vue";
import Settings from "./features/Settings.vue";
import {
  EditPen,
  Files,
  Picture,
  Clock,
  Setting,
} from "@element-plus/icons-vue";

// 路由元信息同时用于侧栏和当前页标题。
const routes = [
  ["/dashboard", Dashboard, "工作台", DataBoard],
  ["/", Editor, "图文创作", EditPen],
  ["/contents", Contents, "内容管理", Files],
  ["/library", Library, "素材中心", Picture],
  ["/tasks", Tasks, "任务管理", Clock],
  ["/settings", Settings, "系统设置", Setting],
].map(([path, component, title, icon]) => ({
  path,
  component,
  meta: { title, icon },
}));
createApp(App)
  .use(createPinia())
  .use(createRouter({ history: createWebHashHistory(), routes }))
  .use(ElementPlus, { locale: zhCn })
  .mount("#app");
