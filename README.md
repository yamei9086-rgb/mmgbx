# MGBX 管理系统 — Railway 一键部署版

## 一键部署到 Railway（推荐）

1. 注册 https://railway.app （可用 GitHub 账号登录）
2. 安装 Railway CLI：`npm i -g @railway/cli` 然后 `railway login`
3. 在本目录执行：
   ```
   railway init        # 按提示创建新项目
   railway up          # 上传并部署
   ```
   或直接在 https://railway.app → **New Project → Deploy from GitHub**，
   把本目录推到 GitHub 仓库后选择该仓库即可。
4. 部署成功后，Railway 自动分配 `https://<项目名>.up.railway.app` 域名。
5. 在 Railway 控制台 **Variables** 里把 `FLASK_SECRET` 改成一个随机强密码。

## 数据持久化
项目已声明持久卷 `/data`（railway.json 的 volumes），会员/账号/客服/实名/工单/站点配置
均写入 `/data/mgx/*.json`，重启与重新部署**不丢失数据**。首次启动自动 seed 示例数据。

## 默认账号
- 管理员：admin / admin123
- 演示会员：demo_user / demo1234（已高级实名）

## 路由速查
- 前端门户首页（行情页）：/  → 登录 /portal/login → 注册 /portal/register
  → 实名认证 /portal/realname → 客服 /portal/contact → 会员中心 /portal/dashboard
- 后台管理：/admin 首页 → /members 会员列表+修改 → /realname-audit 高级实名审核
  → /cs 客服管理 → /site-config 前端布局管理

## 本地开发
```
pip install -r requirements.txt
python app.py          # http://127.0.0.1:5000
```

## 备选部署
- **Render**：本目录推 GitHub → render.com → New Web Service → 构建命令 `pip install -r requirements.txt`、
  启动命令 `gunicorn -b 0.0.0.0:$PORT app:app`、环境变量 `PORT=5000`。
- **云服务器（腾讯云/阿里云/AWS EC2）**：`pip install -r requirements.txt` →
  `gunicorn -b 0.0.0.0:5000 app:app`，再用 Nginx 反代 5000 并配置 HTTPS。
