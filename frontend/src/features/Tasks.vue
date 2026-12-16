<script setup>
import { ref } from "vue";
import { useWorkspace } from "../shared/store";
import { dateText } from "../shared/api";
const store = useWorkspace();
const tab = ref("定时生成");
function events(day) {
  return store.contents.filter(
    (c) =>
      c.due &&
      new Date(c.due * 1000).toLocaleDateString("sv-SE", {
        timeZone: "Asia/Shanghai",
      }) === day,
  );
}
</script>
<template>
  <section>
    <el-tabs v-model="tab">
      <el-tab-pane label="定时生成" name="定时生成">
        <el-table
          :data="store.plans"
          empty-text="在图文创作页选择「定时生成」创建计划"
        >
          <el-table-column
            label="主题"
            prop="draft.topic"
            min-width="150"
          /><el-table-column label="周期" prop="frequency" width="90" />
          <el-table-column label="计划时间（北京时间）" min-width="190"
            ><template #default="{ row }">{{
              dateText(row.due)
            }}</template></el-table-column
          >
          <el-table-column label="运行状态" width="150"
            ><template #default="{ row }"
              >{{ ["已暂停", "运行中", "已完成"][row.enabled] }}
              <el-button
                type="primary"
                link
                v-if="row.enabled !== 2"
                @click="store.save('/schedules/' + row.id + '/toggle')"
                >{{ row.enabled ? "暂停" : "恢复" }}</el-button
              ></template
            ></el-table-column
          >
        </el-table></el-tab-pane
      >
      <el-tab-pane name="执行日志" label="执行日志">
        <el-table :data="store.runs"
          ><el-table-column label="触发时间"
            ><template #default="{ row }">{{
              dateText(row.due)
            }}</template></el-table-column
          ><el-table-column label="状态" prop="state" /><el-table-column
            label="主题 / 原因"
            prop="message"
        /></el-table>
      </el-tab-pane>
      <el-tab-pane name="发布日历" label="发布日历"
        ><el-calendar
          ><template #date-cell="{ data }"
            >{{ data.day.slice(-2) }}
            <div v-for="item in events(data.day)" :key="item.id">
              <el-button
                link
                type="primary"
                @click="$router.push('/contents?state=' + item.state)"
                >{{ item.draft.topic }}</el-button
              >
            </div></template
          ></el-calendar
        ></el-tab-pane
      >
    </el-tabs>
  </section>
</template>
