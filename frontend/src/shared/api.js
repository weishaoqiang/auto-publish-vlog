import axios from "axios";
import { ElMessage } from "element-plus";
// 业务页面只使用相对接口地址，服务地址可通过构建变量切换。
export const base =
  import.meta.env.VITE_API_URL ||
  (location.port === "18764" ? "/api/v1" : "http://127.0.0.1:8000/api/v1");
export const api = axios.create({ baseURL: base });
api.interceptors.response.use(
  (r) => r.data,
  (e) => {
    ElMessage.error(
      e.response?.data?.detail || "操作失败，请检查本地服务与输入内容",
    );
    return Promise.reject(e);
  },
);
export const dateText = (t) =>
  t
    ? new Date(t * 1000).toLocaleString("zh-CN", {
        hour12: false,
        timeZone: "Asia/Shanghai",
      })
    : "—";
export const picture = (draft, i = 0) =>
  draft.images[i]
    ? base + "/materials/" + draft.images[i]
    : base +
      "/poster?topic=" +
      encodeURIComponent(draft.topic || "去山野，追一场日落");
export function download(item) {
  window.location.assign(
    base + "/contents/" + item.id + "/export?version=" + item.version,
  );
}
