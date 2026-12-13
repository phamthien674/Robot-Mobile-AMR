"use strict";
const el = id => document.getElementById(id);
let map, name, cells, keepout, proposed, beforeStroke, oldPoint, anchor, pan, view;
let polygon = [], undo = [], redo = [], zoom = 1, diff = false;
const snapshot = () => [cells.slice(), keepout.slice()];
function remember(state) {
    undo.push(state);
    if (undo.length > 12) undo.shift();
    redo = [];
}
const colors = {"-1":[176,176,168], 0:[254,254,254], 100:[56,12,68]};
const display = (message) => { el("status").textContent = message; };
async function api(path, data) {
    const response = await fetch(path, data === undefined ? undefined : {
        method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(data)
    });
    const result = await response.json();
    if (!response.ok) throw Error(result.error);
    return result;
}
function draw(id, grid, mask, color) {
    const canvas = el(id);
    canvas.width = map.width; canvas.height = map.height;
    const ctx = canvas.getContext("2d");
    const image = ctx.createImageData(map.width, map.height);
    grid.forEach((value, i) => {
        const rgb = mask?.[i] ? [224,80,232] : color(value);
        image.data.set([...rgb,255], i*4);
    });
    ctx.putImageData(image, 0, 0);
}
function show() {
    el("draft").textContent = proposed ? "Dọn nhiễu · xem trước" : "Bản chỉnh sửa";
    const layer = proposed || cells;
    const mask = diff ? layer.map((value, i) => value !== map.cells[i] || keepout[i] !== map.keepout[i]) : keepout;
    draw("edited", layer, mask, value => colors[value]);
    el("edited").style.width = `${zoom * 100}%`;
    if (polygon.length) {
        const ctx = el("edited").getContext("2d");
        ctx.strokeStyle = "#d98400";
        ctx.beginPath();
        polygon.forEach(([x,y], i) => i ? ctx.lineTo(x+.5,y+.5) : ctx.moveTo(x+.5,y+.5));
        ctx.stroke();
        polygon.forEach(([x,y]) => ctx.strokeRect(x-1,y-1,3,3));
    }
}
function costColor(value) {
    if (value === 255) return colors[-1];
    if (value === 254) return colors[100];
    if (value === 253) return [200,240,240];
    if (value === 0) return colors[0];
    return [238 - Math.round(value / 12), 220 - Math.round(value / 6), 232 - Math.round(value / 8)];
}
function payload() {
    if (!map) throw Error("Chọn bản đồ trước");
    return {map:name, cells, keepout};
}
function point(event) {
    const rect = el("edited").getBoundingClientRect();
    return [Math.floor((event.clientX-rect.left)*map.width/rect.width),
            Math.floor((event.clientY-rect.top)*map.height/rect.height)];
}
function paint(x, y) {
    const tool = el("brush").value;
    const radius = Math.min(100, Math.max(0, Math.floor(Number(el("size").value)/map.resolution/2)));
    for (let dy=-radius; dy<=radius; dy++) for (let dx=-radius; dx<=radius; dx++) {
        if (dx*dx+dy*dy>radius*radius || x+dx<0 || x+dx>=map.width || y+dy<0 || y+dy>=map.height) continue;
        const i=(y+dy)*map.width+x+dx;
        if (tool==="keepout" || tool==="remove") keepout[i]=Number(tool==="keepout");
        else cells[i]=Number(tool);
    }
}
function segment(from, to) {
    const steps = Math.max(1, Math.abs(to[0]-from[0]), Math.abs(to[1]-from[1]));
    for (let i=0; i<=steps; i++) paint(...from.map((v,j)=>Math.round(v+(to[j]-v)*i/steps)));
}
el("edited").onpointerdown = event => {
    if (!map || event.button !== 0) return;
    const shape = el("shape").value;
    if (shape === "pan") {
        view = el("viewport");
        pan = [event.clientX, event.clientY, view.scrollLeft, view.scrollTop];
    } else {
        if (proposed) return;
        const hit = point(event);
        if (shape === "polygon") { polygon.push(hit); show(); return; }
        beforeStroke = snapshot();
        anchor = oldPoint = hit;
        if (shape === "brush") paint(...hit);
    }
    el("edited").setPointerCapture(event.pointerId);
    show();
};
el("edited").onpointermove = event => {
    if (pan) {
        view.scrollLeft = pan[2] + pan[0] - event.clientX;
        view.scrollTop = pan[3] + pan[1] - event.clientY;
    } else if (oldPoint && el("shape").value === "brush") {
        const next = point(event);
        segment(oldPoint, next);
        oldPoint = next;
        show();
    }
};
el("edited").onpointerup = event => {
    if (!anchor || !beforeStroke) return;
    const target = point(event);
    const shape = el("shape").value;
    if (shape === "line") segment(anchor, target);
    if (shape === "rect") {
        const cornerA = [anchor[0], target[1]], cornerB = [target[0], anchor[1]];
        segment(anchor, cornerA); segment(cornerA, target);
        segment(target, cornerB); segment(cornerB, anchor);
    }
    remember(beforeStroke);
    beforeStroke = null;
    show();
};
el("edited").onlostpointercapture = () => {
    if (beforeStroke) [cells,keepout] = beforeStroke;
    oldPoint = anchor = beforeStroke = pan = null;
    if (map) show();
};
el("shape").onchange = () => { polygon=[]; if (map) show(); };
const connect = (id, action) => { el(id).onclick = async () => {
    try { await action(); } catch(error) { display(error.message); }
}; };
connect("load", async () => {
    const selected=el("maps").value;
    const loaded=await api("/api/map-file?map="+encodeURIComponent(selected));
    name=selected; map=loaded; cells=map.cells.slice(); keepout=map.keepout.slice(); undo=[]; redo=[]; polygon=[]; proposed=null; diff=false; zoom=1;
    draw("original",map.cells,map.keepout,value=>colors[value]); show();
    el("cost").width=map.width; el("cost").height=map.height;
    display(`Độ phân giải ${map.resolution} m/ô · Origin ${map.origin.join(", ")}`);
});
connect("undo", () => {
    if (proposed) proposed=null;
    else if (undo.length) { redo.push(snapshot()); [cells,keepout]=undo.pop(); }
    if (map) show();
    el("clean").textContent="Xem thử dọn nhiễu";
});
connect("clean", async () => {
    if (proposed) {
        remember(snapshot()); cells=proposed; proposed=null; show();
        el("clean").textContent="Xem thử dọn nhiễu"; return;
    }
    const result=await api("/api/clean",payload());
    proposed=result.cells; show(); el("clean").textContent="Áp dụng dọn nhiễu";
    display(`Ô trống thay đổi ${result.report.free_change_pct.toFixed(2)}%. Duyệt rồi bấm Áp dụng hoặc Hoàn tác.`);
});
function reportText(report) {
    return `Ô trống: ${report.free_change_pct.toFixed(2)}% · Vật cản: ${report.occupied_change_pct.toFixed(2)}% · Ô hành lang thu hẹp: ${report.narrowed_cells}`;
}
connect("preview", async () => {
    const result=await api("/api/validate",payload());
    draw("cost",result.cost,null,costColor); display(reportText(result.report));
});
async function save(select) {
    if (proposed) throw Error("Áp dụng hoặc bỏ bản xem trước trước khi lưu");
    const data=payload();
    const {report}=await api("/api/validate",data);
    if ((report.narrowed_cells || Math.abs(report.free_change_pct)>8 || report.occupied_change_pct>15)
        && !window.confirm(reportText(report)+". Vẫn lưu bản sao?")) return;
    const result=await api("/api/save-all",{...data,select});
    display("Đã lưu "+result.map);
}
connect("save",()=>save(true));
connect("copy",()=>save(false));
connect("redo", () => {
    if (!proposed && redo.length) { undo.push(snapshot()); [cells,keepout]=redo.pop(); show(); }
});
connect("polygon", () => {
    if (!map || proposed || polygon.length < 3) throw Error("Chọn Đa giác và đánh dấu ít nhất ba đỉnh");
    remember(snapshot());
    for (let i=0; i<polygon.length; i++) segment(polygon[i], polygon[(i+1)%polygon.length]);
    polygon=[]; show();
});
connect("diff", () => { if (map) { diff=!diff; show(); } });
connect("in", () => { if (map) { zoom=Math.min(8,zoom*1.25); show(); } });
connect("out", () => { if (map) { zoom=Math.max(.5,zoom/1.25); show(); } });
connect("fit", () => { if (map) { zoom=1; show(); } });
document.addEventListener("keydown", event => {
    if (!event.ctrlKey && !event.metaKey) return;
    const action = {s:"save", z:event.shiftKey ? "redo" : "undo", y:"redo"}[event.key.toLowerCase()];
    if (action) { event.preventDefault(); el(action).click(); }
});
api("/api/maps").then(maps => {
    for (const item of maps) el("maps").add(new Option(item,item));
    const selected = new URLSearchParams(location.search).get("map");
    if (maps.includes(selected)) { el("maps").value=selected; el("load").click(); }
    if (!maps.length) display("Chưa có cặp YAML/PGM trong ~/maps.");
}).catch(error=>display(error.message));
