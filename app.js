"use strict";
const el = id => document.getElementById(id);
const fields = ["topic", "facts", "style", "title", "body"];
let images = [], selected = 0, editing = null, pending, timer;
let jobs = [];
function notify(message) {
  clearTimeout(timer);
  el("notice").textContent = message;
  el("notice").hidden = false;
  timer = setTimeout(() => el("notice").hidden = true, 4500);
}

// Draw the fallback poster entirely offline.
const canvas = document.createElement("canvas");
canvas.width = 1080;
canvas.height = 1440;
const ctx = canvas.getContext("2d");
let lastTopic;
function poster(topic) {
  if (lastTopic === topic) return;
  lastTopic = topic;
  const sky = ctx.createLinearGradient(0, 0, 0, 1100);
  sky.addColorStop(0, "#879fca");
  sky.addColorStop(.52, "#ffceae");
  sky.addColorStop(1, "#ff916b");
  ctx.fillStyle = sky;
  ctx.fillRect(0, 0, 1080, 1440);
  ctx.fillStyle = "#fff3cb";
  ctx.beginPath();
  ctx.arc(726, 703, 142, 0, Math.PI * 2);
  ctx.fill();
  ["#c78b89","#a06e80","#725978","#494567","#292e50","#171f3a"].forEach((color,i) => {
    ctx.fillStyle = color;
    ctx.beginPath();
    ctx.moveTo(0,1440);
    for(let x=0;x<=1080;x+=2) {
      const y = 790 + i*104 + 99*Math.sin(x/247+i*2) + 33*Math.cos(x/74+i*8)
        + 11*Math.sin(x/24+i) + 5*Math.sin(x/6) + 3*Math.sin(x*37+i);
      ctx.lineTo(x,y);
    }
    ctx.lineTo(1080,1440);
    ctx.fill();
  });
  const chars = Array.from(topic || "去山野，追一场日落");
  const width = Math.max(6, Math.ceil(chars.length/4));
  ctx.fillStyle = "white";
  ctx.font = "bold " + Math.min(124, Math.floor(900/width)) + "px Microsoft YaHei,sans-serif";
  for(let i=0;i<chars.length;i+=width) {
    ctx.fillText(chars.slice(i,i+width).join(""),80,204+i/width*135,920);
  }
}
let coverUrl;
function preview() {
  if (coverUrl) URL.revokeObjectURL(coverUrl);
  if (images.length) {
    coverUrl = URL.createObjectURL(images[selected]);
    el("cover").src = coverUrl;
  } else {
    poster(el("topic").value.trim());
    el("cover").src = canvas.toDataURL();
  }
  el("page").textContent = images.length ? (selected+1)+" / "+images.length : "模板海报";
  el("headline").textContent = el("title").value || "图文标题";
  el("caption").textContent = el("body").value || "正文和话题将在这里显示";
}
function action(name, callback) {
  const btn = document.createElement("button");
  btn.textContent = name;
  btn.onclick = callback;
  return btn;
}
function refresh() {
  el("tools").hidden = !images.length;
  el("hint").hidden = !!images.length;
  el("thumbs").replaceChildren(...images.map((file,i) => {
    const btn = action("", () => { selected=i; refresh(); });
    const img = new Image();
    img.alt = "图片 "+(i+1);
    img.src = URL.createObjectURL(file);
    img.onload = () => URL.revokeObjectURL(img.src);
    if (selected===i) btn.className="selected";
    btn.append(img);
    return btn;
  }));
  preview();
}
el("upload").onclick = () => el("files").click();
el("files").onchange = async event => {
  const added = Array.from(event.target.files);
  event.target.value = "";
  if (added.length+images.length>9) return notify("最多添加 9 张图片");
  for(const file of added) {
    if(!["image/png","image/jpeg","image/webp"].includes(file.type) || file.size>20*1024*1024)
      return notify("请选择 20 MB 以内的 JPG、PNG 或 WebP");
    try { (await createImageBitmap(file)).close(); }
    catch { return notify("无法读取图片，请重新选择"); }
  }
  if (images.length+added.length>9) return notify("最多添加 9 张图片");
  images.push(...added);
  refresh();
};
el("remove").onclick = () => { images.splice(selected,1); selected=0; refresh(); };
el("first").onclick = () => { images.unshift(...images.splice(selected,1)); selected=0; refresh(); };
for(const id of ["topic","title","body"]) el(id).oninput = preview;

function compose(job) {
  const topic = job.topic;
  const points = job.facts.split(/\n/).map(line=>line.trim()).filter(Boolean);
  const tag = "#"+topic.replace(/[\s#，。！？、]/g,"");
  const bullets = points.map(line=>"· "+line).join("\n");
  if(job.style==="活动邀约") {
    job.title = "发来一份邀请｜"+topic;
    job.body = ["想约你一起参加「"+topic+"」！",bullets,"你想和谁一起来？",tag+" #活动分享"];
  } else if(job.style==="简洁介绍") {
    job.title = topic;
    job.body = [bullets || "一组图带你了解"+topic,tag];
  } else {
    job.title = "今日分享｜"+topic;
    job.body = ["今天想和大家聊聊「"+topic+"」。",points.join("\n"),"哪一点最吸引你？",tag+" #日常分享"];
  }
  job.body = job.body.filter(Boolean).join("\n\n");
  return job;
}
function read() {
  const values = Object.fromEntries(fields.map(id=>[id,el(id).value.trim()]));
  return {...values, images:[...images], id:editing || crypto.randomUUID()};
}
function load(job={}) {
  editing = job.id || null;
  for(const id of fields) el(id).value = job[id] || "";
  if (!job.style) el("style").selectedIndex=0;
  images = [...(job.images || [])];
  selected = 0;
  el("save").textContent = editing ? "更新为草稿" : "保存草稿";
  refresh();
  window.scrollTo(0,0);
}
el("reset").onclick = () => load();
el("example").onclick = () => load(compose({topic:"周末山野徒步",facts:"周六下午三点，山脚集合\n沿松林小径走到观景台\n带上水和薄外套，一起等日落"}));
el("generate").onclick = () => {
  const job = read();
  if(!job.topic) return notify("请先输入宣传主题");
  compose(job);
  el("title").value = job.title;
  el("body").value = job.body;
  preview();
};
el("copy").onclick = async () => {
  const {title,body} = read();
  if(!title && !body) return notify("请先填写文案");
  try { await navigator.clipboard.writeText([title,body].filter(Boolean).join("\n\n")); notify("已复制标题和正文"); }
  catch { notify("请在编辑区手动选择并复制文案"); }
};
el("download").onclick = () => {
  const link = document.createElement("a");
  link.href = el("cover").src;
  link.download = images[selected]?.name || "主题海报.png";
  link.click();
};

const database = new Promise((resolve,reject) => {
  const request = indexedDB.open("shiguang",1);
  request.onupgradeneeded = () => request.result.createObjectStore("jobs",{keyPath:"id"});
  request.onsuccess = () => resolve(request.result);
  request.onerror = () => reject(request.error);
});
// Process overdue jobs in the same transaction as the read, including across tabs.
async function sync(change) {
  const db = await database;
  return new Promise((resolve,reject) => {
    const tx = db.transaction("jobs","readwrite");
    const store = tx.objectStore("jobs");
    if(change) change(store);
    const request = store.getAll();
    const messages = [];
    request.onsuccess = () => {
      for(const job of request.result) {
        if(!job.at || job.at>Date.now()) continue;
        if(job.state==="待生成") compose(job).state="待审核";
        else if(job.state==="已排期") job.state="待发布";
        else continue;
        store.put(job);
        messages.push(job.topic+" · "+job.state);
      }
    };
    tx.onabort = () => reject(tx.error);
    tx.oncomplete = () => {
      jobs = request.result.sort((a,b)=>b.updated-a.updated);
      showJobs();
      if(messages.length) notify(messages.join("，"));
      resolve();
    };
  });
}
function showJobs() {
  const due = jobs.filter(job=>job.state==="待发布").length;
  el("count").textContent = "任务列表 ("+jobs.length+")";
  el("status").textContent = due ? due+" 条待手动发布" : "";
  document.title = (due ? "("+due+" 待发布) " : "")+"拾光 · 图文工作台";
  const list = el("list");
  list.textContent = jobs.length ? "" : "暂无任务";
  for(const job of jobs) {
    const row = document.createElement("article");
    const info = document.createElement("div");
    const label = document.createElement("small");
    info.textContent = job.topic;
    label.textContent = job.state + (job.at ? " · "+new Date(job.at).toLocaleString("zh-CN") : "");
    info.append(document.createElement("br"),label);
    row.append(info,action("打开",()=>load(job)));
    if(["已排期","待生成"].includes(job.state))
      row.append(action("取消任务",()=>save(job,"草稿")));
    if(job.state==="待发布")
      row.append(action("标记已发布",()=>save(job,"已手动发布")));
    row.append(action("删除",async ()=>{
      if(!confirm("删除任务「"+job.topic+"」？")) return;
      await sync(store=>store.delete(job.id));
      if(editing===job.id) load();
    }));
    list.append(row);
  }
}
async function save(job,state,at=null) {
  if(!job.topic) return notify("请先填写宣传主题");
  try {
    await sync(store=>store.put({...job,state,at,updated:Date.now()}));
    if(editing===job.id || !job.state) load();
    el("dialog").close();
    notify("已保存到任务列表 · "+state);
  } catch { el("dialog").close(); notify("保存失败，请检查浏览器本地存储空间"); }
}
el("save").onclick = () => save(read(),"草稿");
function plan(state) {
  const job = read();
  if(!job.topic) return notify("请先填写宣传主题");
  if(state==="已排期" && (!job.title || !job.body)) return notify("请先生成或填写标题和正文");
  pending = {job,state};
  el("action").textContent = state==="待生成" ? "设置生成时间" : "确认抖音发布提醒";
  el("details").textContent = (editing ? "将替换当前任务。\n" : "") + (state==="待生成"
    ? job.topic+" · "+job.style+"\n到点根据主题和亮点重新生成文案，进入待审核。"
    : (images.length || 1)+" 张图片 · 手动发布\n"+job.title+"\n"+job.body);
  const date = new Date(Date.now()+3600000);
  el("time").value = new Date(date.getTime()-date.getTimezoneOffset()*60000).toISOString().slice(0,16);
  el("dialog").showModal();
}
el("schedule").onclick = () => plan("已排期");
el("later").onclick = () => plan("待生成");
el("cancel").onclick = () => el("dialog").close();
el("form").onsubmit = event => {
  event.preventDefault();
  const at = new Date(el("time").value).getTime();
  if(!(at>Date.now())) return alert("请选择未来时间");
  save(pending.job,pending.state,at);
};
load();
function check() {
  sync().catch(()=>notify("无法访问本地任务，请检查浏览器存储权限"));
}
check();
setInterval(()=> {
  if(jobs.some(job=>["待生成","已排期"].includes(job.state) && job.at<=Date.now())) check();
},1000);
window.addEventListener("focus",check);
// 由原页面读取同一浏览器中的图片，新站点通过文件迁移。
el("exportOld").onclick = async () => {
  await sync();
  const records = [];
  for (const job of jobs) {
    const images = [];
    for (const file of job.images || []) {
      images.push(await new Promise((resolve, reject) => {
        const reader = new FileReader();
        reader.onload = () => resolve(reader.result);
        reader.onerror = reject;
        reader.readAsDataURL(file);
      }));
    }
    records.push({...job, images});
  }
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob([JSON.stringify(records)], {type:"application/json"}));
  link.download = "拾光旧版任务.json";
  link.click();
  setTimeout(() => URL.revokeObjectURL(link.href), 3000);
};
