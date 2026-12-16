<script setup>
import Assist from "./Assist.vue";
import { computed, ref } from "vue";
import { useRoute } from "vue-router";
import { ElMessage, ElMessageBox } from "element-plus";
import { useWorkspace } from "../shared/store";
import { picture, dateText, download } from "../shared/api";
const store = useWorkspace();
const filter = ref(useRoute().query.state || "全部"),
  search = ref(""),
  detail = ref(null);
const items = computed(() =>
  store.contents.filter(
    (c) =>
      (filter.value === "全部" || filter.value === c.state) &&
      (c.draft.topic + c.draft.title).includes(search.value),
  ),
);
async function confirm(row) {
  await ElMessageBox.confirm(
    "确认已经在抖音手动发布这篇图文？",
    "回填发布结果",
  );
  await store.save("/publications/" + row.publication + "/已手动发布");
}
async function copy() {
  await navigator.clipboard.writeText(
    detail.value.draft.title + "\n\n" + detail.value.draft.body,
  );
  ElMessage.success("已复制");
}
</script>
<template>
  <section>
    <div class="line">
      <el-radio-group v-model="filter"
        ><el-radio-button
          v-for="s in [
            '全部',
            '草稿',
            '待审核',
            '已排期',
            '待发布',
            '已手动发布',
          ]"
          :key="s"
          :value="s"
          >{{ s }}</el-radio-button
        ></el-radio-group
      ><el-input
        style="width: 185px"
        clearable
        v-model="search"
        placeholder="搜索主题、标题"
      />
    </div>
    <p class="assist-note">
      一键投稿会将图文上传到 Edge
      当前登录的抖音账号，首次使用请扫码。最后由你在抖音确认发布。
    </p>
    <el-table
      :data="items"
      empty-text="暂无图文，点击右上角新建"
      style="margin-top: 20px"
    >
      <el-table-column label="图文" min-width="230"
        ><template #default="{ row }"
          ><div class="line">
            <img
              class="thumb"
              :src="picture(row.draft)"
              @click="detail = row"
            /><el-button link @click="detail = row">{{
              row.draft.topic
            }}</el-button>
          </div></template
        ></el-table-column
      >
      <el-table-column label="状态" width="120"
        ><template #default="{ row }"
          ><el-tag>{{ row.state }}</el-tag></template
        ></el-table-column
      >
      <el-table-column label="提醒时间（北京时间）" width="185"
        ><template #default="{ row }">{{
          dateText(row.due)
        }}</template></el-table-column
      >
      <el-table-column label="操作" min-width="330" fixed="right"
        ><template #default="{ row }"
          ><div class="line">
            <Assist
              v-if="['已排期', '待发布'].includes(row.state)"
              :item="row"
              compact
            />
            <el-button type="primary" link @click="detail = row"
              >查看详情</el-button
            >
            <el-button
              v-if="row.state !== '已手动发布'"
              link
              @click="$router.push('/?id=' + row.id)"
              >编辑</el-button
            >
            <el-button
              v-if="['已排期', '待发布'].includes(row.state)"
              link
              @click="
                store.save('/publications/' + row.publication + '/已取消')
              "
              >取消排期</el-button
            >
            <el-button
              v-if="row.state === '待发布'"
              type="success"
              link
              @click="confirm(row)"
              >标记已发布</el-button
            >
          </div></template
        ></el-table-column
      ></el-table
    >
  </section>
  <el-dialog
    :model-value="!!detail"
    @close="detail = null"
    title="抖音图文"
    width="min(600px,95%)"
  >
    <template v-if="detail">
      <el-image
        v-for="i in detail.draft.images.length || 1"
        :key="i"
        class="thumb"
        fit="cover"
        :src="picture(detail.draft, i - 1)"
        :preview-src-list="[picture(detail.draft, i - 1)]"
        preview-teleported
      />
      <h3>{{ detail.draft.title }}</h3>
      <p class="copy">{{ detail.draft.body }}</p>
      <Assist
        v-if="['已排期', '待发布'].includes(detail.state)"
        :key="detail.id"
        :item="detail"
      />
      <p v-else-if="detail.state !== '已手动发布'">
        审核并排期后可使用抖音辅助发布。
      </p>
      <div class="line">
        <el-button @click="copy">复制文案</el-button
        ><el-button @click="download(detail)">下载图文包</el-button
        ><a href="https://creator.douyin.com/" target="_blank" rel="noreferrer"
          >打开抖音创作者中心 ↗</a
        >
      </div></template
    ></el-dialog
  >
</template>
