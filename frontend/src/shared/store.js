import { defineStore } from "pinia";
import { api } from "./api";
import { ElMessage } from "element-plus";
export const useWorkspace = defineStore("workspace", {
  state: () => ({
    aiJobs: [],
    videoDue: 0,
    contents: [],
    plans: [],
    catalog: [],
    runs: [],
    materials: [],
    worker: false,
    loaded: false,
    revision: 0,
  }),
  actions: {
    async refresh() {
      // 后发出的请求优先，避免慢轮询覆盖刚保存的数据。
      const revision = ++this.revision;
      const data = await api.get("/workspace");
      if (this.revision !== revision) return;
      const due = data.contents.filter((c) => c.state === "待发布").length;
      if (
        this.loaded &&
        due > this.contents.filter((c) => c.state === "待发布").length
      )
        ElMessage.success("有图文到达发布时间");
      if (this.loaded && data.videoDue > this.videoDue)
        ElMessage.success("有视频到达发布时间");
      const total = due + (data.videoDue || 0);
      document.title =
        (total ? "(" + total + " 待发布) " : "") + "拾光 · 工作台";
      this.$patch({ ...data, loaded: true });
    },
    async save(url, payload) {
      const result = await api.post(url, payload);
      await this.refresh();
      ElMessage.success("操作成功");
      return result;
    },
  },
});
