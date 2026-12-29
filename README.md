# 拍照识题 Agent

2601B 第二周周考技能题：FastAPI + LangChain `create_agent` + Vue3 前端。

## 功能

- JWT 注册 / 登录 / 个人信息
- 题目图片识别 + 文字提问
- 联网搜索解题（Tavily / DuckDuckGo）
- 自定义工具：加入收藏、查看/删除/清空收藏（从 Context 读 user_id）
- SQLite 会话历史 + SSE 流式输出
- OSS 预签名上传（未配置 OSS 时本地上传兜底）

## 快速启动

### 1. 配置环境变量

复制 `.env.example` 为 `.env`，至少填写：

```env
DASHSCOPE_API_KEY=你的千问Key
```

### 2. 后端

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -r requirements.txt
uvicorn app.main:app --host 0.0.0.0 --port 8001 --reload
```

### 3. 前端

```bash
cd photo-solver-frontend
npm install
npm run dev
```

浏览器打开：http://localhost:5173/login

## Git Flow

- `main`：受保护，只接受 PR
- `dev`：集成分支
- `feature/*`：功能开发分支，合并回 `dev` 后提 PR 到 `main`
