# 3. 功能分支开发 → 手动合并到 dev

试题要求：

- 开发某一块功能时，从 **dev** 切出功能分支
- 开发完毕后 **手动合并到 dev**（不要用 PR 合到 dev）

## 示例：做认证功能

```powershell
cd C:\Users\杨晓旭\Desktop\杨晓旭

# 1）回到最新的 dev
git checkout dev
git pull origin dev

# 2）切出功能分支
git checkout -b feature/auth

# 3）改代码……保存后提交
git add .
git commit -m "feat: 完成注册登录与 JWT"

# 4）手动合并回 dev（试题要求）
git checkout dev
git merge feature/auth

# 5）把 dev 推到远程（可选，方便备份）
git push origin dev
```

## 建议的功能分支名（可按实际拆）

| 分支名 | 做什么 |
| --- | --- |
| `feature/auth` | 注册 / 登录 / `/auth/me` |
| `feature/oss-upload` | 图片预签名上传 |
| `feature/chat-stream` | SSE 流式解题 + Agent |
| `feature/favorites` | 收藏工具 |
| `feature/history` | 历史消息 GET/DELETE |

每个功能重复：**checkout dev → 新分支 → 提交 → merge 回 dev**。

## 录屏时怎么演示更清晰

1. 先 `git checkout -b feature/xxx`
2. 随便改一个小文件或加一行注释，再 `git commit`
3. `git checkout dev` → `git merge feature/xxx`
4. 终端里能看到 merge 过程
