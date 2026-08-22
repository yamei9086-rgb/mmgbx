# -*- coding: utf-8 -*-
"""
MGBX 后台管理系统 + 前端会员门户（Railway 部署版）
- 后台：/admin 首页 /members 会员列表+修改 /realname-audit 高级实名审核 /cs 客服管理 /site-config 前端布局管理
- 前端门户：/ 行情首页 /portal/login /portal/register /portal/realname /portal/contact /portal/dashboard
- API：注册/登录/会员CRUD/审核/实名提交审核/客服CRUD/站点配置/客服工单
- 数据持久化：优先使用 RAILWAY_VOLUME_MOUNT_PATH 或 /data 持久卷；不存在则回退 ./data
"""
import os, json, time, uuid, base64, re
from datetime import datetime
from flask import Flask, request, jsonify, render_template, redirect, url_for, session, send_from_directory

app = Flask(__name__, static_folder="static", template_folder="templates")
app.secret_key = os.environ.get("FLASK_SECRET", "mgbx-railway-secret")

# ---------- 数据路径（持久卷） ----------
VOLUME = os.environ.get("RAILWAY_VOLUME_MOUNT_PATH") or "/data"
DATA_DIR = os.path.join(VOLUME, "mgbx") if os.path.exists(VOLUME) else os.path.join(os.path.dirname(__file__), "data")
os.makedirs(DATA_DIR, exist_ok=True)
UPLOAD_DIR = os.path.join(os.path.dirname(__file__), "static", "uploads", "realname")
os.makedirs(UPLOAD_DIR, exist_ok=True)

def _path(name): return os.path.join(DATA_DIR, name)

def load(name, default):
    p = _path(name)
    if not os.path.exists(p):
        with open(p, "w", encoding="utf-8") as f: json.dump(default, f, ensure_ascii=False, indent=2)
        return default[:]
    with open(p, "r", encoding="utf-8") as f:
        try: return json.load(f)
        except: return default[:]

def save(name, data):
    with open(_path(name), "w", encoding="utf-8") as f: json.dump(data, f, ensure_ascii=False, indent=2)

# 持久化数据
MEMBERS   = load("members.json", [])
ACCOUNTS  = load("accounts.json", [])
TICKETS   = load("tickets.json", [])
CS_CH     = load("cs_channels.json", [])
REALNAMES = load("realnames.json", [])
SITE_CFG  = load("site_config.json", [{
    "key":"site","site_name":"MGBX","logo_text":"M","footer":"© MGBX. All rights reserved.",
    "hero_title":"THE FREEST ASSET","hero_sub":"自由交易 全球资产",
    "hero_notice":"系统升级完成，全新交易体验已上线","show_notice":True,
    "pairs":[{"code":"BTC/USDT","name":"Bitcoin","price":67432.18,"chg":2.34,"enabled":True},
             {"code":"ETH/USDT","name":"Ethereum","price":3521.07,"chg":-1.12,"enabled":True},
             {"code":"Gold","name":"Gold","price":2367.40,"chg":0.87,"enabled":True},
             {"code":"Silver","name":"Silver","price":28.63,"chg":-0.45,"enabled":True}],
    "cs_banner_title":"online service","cs_banner_sub":"Respond enthusiastically anytime, anywhere"
}])

def _next_mid():
    used = [m.get("member_id",0) for m in MEMBERS]
    return max(used+[28384]) + 1

def _alias(m):
    """会员->前端字段（修复之前后台列表空白的字段不匹配问题）"""
    real = bool(m.get("realname")) if m.get("realname") is not None else False
    return {
        "id": m.get("member_id") or m.get("id"),
        "username": m.get("username") or m.get("account") or "",
        "nickname": m.get("nickname") or m.get("username") or "",
        "phone": m.get("phone") or "", "email": m.get("email") or "",
        "agent_line": m.get("agent_line") or "曹操",
        "status": {"tradable": m.get("tradable",True), "loginable": m.get("loginable",True),
                   "online": m.get("online",False), "realname": real},
        "realname": real,
        "balances": m.get("balances") or {"JPY":0,"USD":0,"KRW":0,"USDT":0,"BTC":0},
        "register_time": m.get("created_at") or m.get("register_time") or "",
        "ip": m.get("ip") or "", "reg_addr": m.get("reg_addr") or "",
        "audit_status": m.get("audit_status") or "pending",
        "realname_level": m.get("realname_level",0),
        "realname_audit": m.get("realname_audit"),
        "invite_code": m.get("invite_code") or "",
        "remark": m.get("remark") or "", "dama": m.get("dama",0),
        "login_status": "可登陆" if m.get("loginable",True) else "不可登陆",
        "trade_status": "可交易" if m.get("tradable",True) else "不可交易",
    }

# ---------- 种子数据（首次启动） ----------
def seed_if_empty():
    global MEMBERS, ACCOUNTS, CS_CH
    if not ACCOUNTS:
        ACCOUNTS = [{"username":"admin","password":"admin123","role":"admin"},
                    {"username":"demo_user","password":"demo1234","role":"member","member_id":28385}]
        save("accounts.json", ACCOUNTS)
    if not MEMBERS:
        MEMBERS = [{"member_id":28385,"username":"demo_user","nickname":"09076879983","phone":"09076879983",
            "email":"demo@example.com","agent_line":"曹操","realname":True,"realname_level":2,
            "loginable":True,"tradable":True,"online":False,"audit_status":"approved",
            "balances":{"JPY":0,"USD":0,"KRW":0,"USDT":0,"BTC":0},"created_at":"2026-06-27 10:00:00",
            "ip":"::1","reg_addr":"日本 东京都 Minato","invite_code":"3689","remark":"","dama":0}]
        save("members.json", MEMBERS)
    if not CS_CH:
        CS_CH = [{"id":1,"name":"邮箱","link":"123456@gmail.com","status":"disabled","type":"copy","cs_type":"邮箱"},
                 {"id":2,"name":"在线客服","link":"https://16.163.174.166:1599/chat/index?channelId=1fc275216071461ba89c6912b5fb6fd1","status":"enabled","type":"jump","cs_type":"自定义网页客服"},
                 {"id":3,"name":"LINE专线","link":"https://line.me/ti/p/jSZLEBP95u","status":"disabled","type":"jump","cs_type":"LINE"}]
        save("cs_channels.json", CS_CH)
    if not REALNAMES: save("realnames.json", REALNAMES)
    if not TICKETS: save("tickets.json", TICKETS)
seed_if_empty()

# ================= API =================
@app.route("/api/register", methods=["POST"])
def api_register():
    d = request.json or {}
    uname = (d.get("username") or d.get("phone") or d.get("email") or "").strip()
    pwd = d.get("password") or ""
    if not uname or not pwd: return jsonify(ok=False, msg="用户名与密码必填"), 400
    if any(a["username"]==uname for a in ACCOUNTS): return jsonify(ok=False, msg="账号已存在"), 400
    if len(pwd)<6 or len(pwd)>12: return jsonify(ok=False, msg="密码需 6-12 位"), 400
    mid = _next_mid()
    m = {"member_id":mid,"username":uname,"nickname":uname,"phone":d.get("phone") or uname,
         "email":d.get("email") or "","agent_line":"曹操","realname":False,"realname_level":0,
         "loginable":True,"tradable":True,"online":False,"audit_status":"pending",
         "balances":{"JPY":0,"USD":0,"KRW":0,"USDT":0,"BTC":0},"created_at":datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
         "ip":request.headers.get("X-Forwarded-For",request.remote_addr or ""),"reg_addr":"","invite_code":d.get("invite_code") or "","remark":"","dama":0}
    MEMBERS.append(m); save("members.json", MEMBERS)
    ACCOUNTS.append({"username":uname,"password":pwd,"role":"member","member_id":mid}); save("accounts.json", ACCOUNTS)
    return jsonify(ok=True, msg="注册成功，等待后台审核", member_id=mid, username=uname)

@app.route("/api/login", methods=["POST"])
def api_login():
    d = request.json or {}; uname = (d.get("username") or "").strip(); pwd = d.get("password") or ""
    a = next((a for a in ACCOUNTS if a["username"]==uname and a["password"]==pwd), None)
    if not a: return jsonify(ok=False, msg="账号或密码错误"), 401
    m = next((m for m in MEMBERS if m.get("member_id")==a.get("member_id")), None)
    return jsonify(ok=True, username=uname, role=a.get("role"), member_id=a.get("member_id"),
                   member=(_alias(m) if m else None))

@app.route("/api/members", methods=["GET"])
def api_members():
    kw = request.args.get("kw","").lower(); st = request.args.get("status",""); lv = request.args.get("level","")
    rows = MEMBERS[:]
    if kw: rows=[m for m in rows if kw in str(m.get("username","")).lower() or kw in str(m.get("phone","")).lower() or kw in str(m.get("email","")).lower()]
    if st=="pending": rows=[m for m in rows if m.get("audit_status")!="approved"]
    if lv=="realname2": rows=[m for m in rows if m.get("realname_level",0)>=2]
    list_ = [_alias(m) for m in rows]
    stats = {"total":len(MEMBERS),"pending":sum(1 for m in MEMBERS if m.get("audit_status")!="approved"),
             "approved":sum(1 for m in MEMBERS if m.get("audit_status")=="approved"),
             "rejected":sum(1 for m in MEMBERS if m.get("audit_status")=="rejected")}
    return jsonify(ok=True, data=list_, stats=stats)

@app.route("/api/member/<int:uid>", methods=["GET"])
def api_member(uid):
    m = next((m for m in MEMBERS if m.get("member_id")==uid), None)
    if not m: return jsonify(ok=False, msg="会员不存在"), 404
    r = _alias(m); r["realname_records"]=[rn for rn in REALNAMES if rn.get("member_id")==uid]
    return jsonify(ok=True, data=r)

@app.route("/api/member/<int:uid>", methods=["PUT"])
def api_member_put(uid):
    m = next((m for m in MEMBERS if m.get("member_id")==uid), None)
    if not m: return jsonify(ok=False, msg="会员不存在"), 404
    d = request.json or {}
    for k in ["nickname","phone","email","agent_line","remark"]:
        if k in d: m[k]=d[k]
    if "dama" in d: m["dama"]=int(d.get("dama") or 0)
    if "login_status" in d: m["loginable"]= d["login_status"]=="可登陆"
    if "trade_status" in d: m["tradable"]= d["trade_status"]=="可交易"
    if d.get("password"): 
        a=next((a for a in ACCOUNTS if a.get("member_id")==uid),None)
        if a: a["password"]=d["password"]; save("accounts.json",ACCOUNTS)
    save("members.json", MEMBERS); return jsonify(ok=True)

@app.route("/api/member/<int:uid>/audit", methods=["POST"])
def api_member_audit(uid):
    m = next((m for m in MEMBERS if m.get("member_id")==uid), None)
    if not m: return jsonify(ok=False, msg="会员不存在"), 404
    d=request.json or {}; act=d.get("action","approve")
    m["audit_status"]="approved" if act=="approve" else "rejected"
    m["audit_note"]=d.get("note",""); m["audit_time"]=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save("members.json", MEMBERS); return jsonify(ok=True)

# 实名
@app.route("/api/realname/submit", methods=["POST"])
def api_realname_submit():
    d=request.json or {}; uid=int(d.get("member_id") or 0)
    m=next((m for m in MEMBERS if m.get("member_id")==uid), None)
    if not m: return jsonify(ok=False, msg="请先登录后再提交实名认证"), 401
    rid=uuid.uuid4().hex[:8]
    rec={"id":rid,"member_id":uid,"username":m.get("username"),"doc_type":d.get("doc_type","身份证"),
         "real_name":d.get("real_name",""),"doc_no":d.get("doc_no",""),
         "front_path":None,"back_path":None,"status":"pending",
         "submitted_at":datetime.now().strftime("%Y-%m-%d %H:%M:%S"),"audited_at":None,"note":""}
    for side,key in [("front","front_data"),("back","back_data")]:
        b64=d.get(key); 
        if b64 and "base64," in b64:
            try:
                raw=base64.b64decode(b64.split("base64,")[1]); 
                fn=f"{rid}_{side}.png"; open(os.path.join(UPLOAD_DIR,fn),"wb").write(raw)
                rec[f"{side}_path"]=f"/static/uploads/realname/{fn}"
            except Exception as e: rec[f"{side}_path"]=None
    REALNAMES.append(rec); save("realnames.json", REALNAMES)
    m["realname_audit"]=rec["status"]; save("members.json", MEMBERS)
    return jsonify(ok=True, msg="认证信息已提交，等待后台审核", record_id=rid)

@app.route("/api/realname", methods=["GET"])
def api_realname_list():
    return jsonify(ok=True, data=[{**r,"member":next((mm.get("username") for mm in MEMBERS if mm.get("member_id")==r.get("member_id")),""),} for r in REALNAMES])

@app.route("/api/realname/<rid>", methods=["GET"])
def api_realname_one(rid):
    r=next((rn for rn in REALNAMES if rn.get("id")==rid),None)
    if not r: return jsonify(ok=False, msg="记录不存在"), 404
    return jsonify(ok=True, data=r)

@app.route("/api/realname/<rid>/audit", methods=["POST"])
def api_realname_audit(rid):
    r=next((rn for rn in REALNAMES if rn.get("id")==rid),None)
    if not r: return jsonify(ok=False, msg="记录不存在"), 404
    d=request.json or {}; act=d.get("action","approve")
    r["status"]="approved" if act=="approve" else "rejected"
    r["note"]=d.get("note",""); r["audited_at"]=datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    save("realnames.json", REALNAMES)
    m=next((mm for mm in MEMBERS if mm.get("member_id")==r.get("member_id")),None)
    if m:
        if act=="approve": m["realname"]=True; m["realname_level"]=2
        else: m["realname"]=False; m["realname_level"]=0
        m["realname_audit"]=r["status"]; save("members.json", MEMBERS)
    return jsonify(ok=True)

# 客服渠道
@app.route("/api/cs", methods=["GET"])
@app.route("/api/cs-channels", methods=["GET"])
def api_cs_list():
    return jsonify(ok=True, data=CS_CH[:])
@app.route("/api/cs", methods=["POST"])
@app.route("/api/cs-channels", methods=["POST"])
def api_cs_add():
    d=request.json or {}; nid=(max([c["id"] for c in CS_CH]+[0])+1)
    c={"id":nid,"name":d.get("name",""),"link":d.get("link",""),"status":d.get("status","enabled"),
       "type":d.get("type","jump"),"cs_type":d.get("cs_type","自定义网页客服"),
       "lang":d.get("lang",""),"file":d.get("file","")}
    CS_CH.append(c); save("cs_channels.json", CS_CH); return jsonify(ok=True, data=c)
@app.route("/api/cs/<int:cid>", methods=["PUT"])
@app.route("/api/cs-channels/<int:cid>", methods=["PUT"])
def api_cs_put(cid):
    c=next((c for c in CS_CH if c["id"]==cid),None)
    if not c: return jsonify(ok=False, msg="不存在"), 404
    for k in ["name","link","status","type","cs_type","lang","file"]:
        if k in request.json: c[k]=request.json[k]
    save("cs_channels.json", CS_CH); return jsonify(ok=True)
@app.route("/api/cs/<int:cid>", methods=["DELETE"])
@app.route("/api/cs-channels/<int:cid>", methods=["DELETE"])
def api_cs_del(cid):
    global CS_CH; CS_CH=[c for c in CS_CH if c["id"]!=cid]; save("cs_channels.json", CS_CH); return jsonify(ok=True)

# 客服工单
@app.route("/api/tickets", methods=["GET"])
def api_tickets(): return jsonify(ok=True, data=TICKETS[:])
@app.route("/api/tickets", methods=["POST"])
def api_ticket_add():
    d=request.json or {}; nid=(max([t.get("id",0) for t in TICKETS]+[0])+1)
    t={"id":nid,"name":d.get("name",""),"contact":d.get("contact",""),"type":d.get("type","general"),
       "detail":d.get("detail",""),"status":"open","created_at":datetime.now().strftime("%Y-%m-%d %H:%M:%S"),
       "reply":""}
    TICKETS.append(t); save("tickets.json", TICKETS); return jsonify(ok=True, data=t)

# 站点配置（前端布局管理）
@app.route("/api/site-config", methods=["GET"])
def api_site_get(): return jsonify(ok=True, data=SITE_CFG[0])
@app.route("/api/site-config", methods=["PUT"])
def api_site_put():
    SITE_CFG[0]=request.json or SITE_CFG[0]; save("site_config.json", SITE_CFG); return jsonify(ok=True)

# ================= 页面 =================
@app.route("/")
def page_home(): return render_template("index.html", cfg=SITE_CFG[0])
@app.route("/portal/login")
@app.route("/portal/register")
@app.route("/portal/realname")
@app.route("/portal/contact")
@app.route("/portal/dashboard")
def page_portal(): return render_template("portal.html", cfg=SITE_CFG[0], page=request.path.split("/")[-1] or "dashboard")
@app.route("/admin")
@app.route("/members")
@app.route("/realname-audit")
@app.route("/cs")
@app.route("/site-config")
@app.route("/member/<int:uid>")
def page_admin(uid=None): return render_template("index.html", cfg=SITE_CFG[0], page="admin")
@app.route("/portal")
def page_portal_root(): return redirect(url_for("page_home"))

@app.route("/health")
def health(): return jsonify(ok=True, service="mgbx", time=datetime.now().strftime("%Y-%m-%d %H:%M:%S"))

if __name__ == "__main__":
    port=int(os.environ.get("PORT",5000)); app.run(host="0.0.0.0", port=port)
