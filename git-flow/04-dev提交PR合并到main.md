# 4. 全部功能做完：dev 提 PR 合并到 main

试题要求：

- **主分支不可以直接推送代码，必须提交 PR**
- 所有功能开发完毕后，把 **dev** 推远程，再 **提 PR 合并进 main**

## 命令行方式（推荐，你已登录 gh）

```powershell
cd C:\Users\杨晓旭\Desktop\杨晓旭

# 1）确保本地 dev 最新并推远程
git checkout dev
git push -u origin dev

# 2）创建 Pull Request：base=main，head=dev
gh pr create --repo yxx899/aisichu --base main --head dev --title "合并拍照识题 Agent 全部功能" --body "## Summary
- 注册 / 登录 / JWT / 个人信息
- 拍照识题 + 联网搜索 + SSE 流式输出
- 收藏工具（Context 注入 user_id）
- 会话历史 SQLite 持久化
"

# 3）合并 PR（网页点 Merge 也可以）
gh pr merge --repo yxx899/aisichu --merge
```

## 网页方式

1. 打开 https://github.com/yxx899/aisichu
2. 点 **Pull requests** → **New pull request**
3. base 选 `main`，compare 选 `dev`
4. Create pull request → Merge pull request

合并后本地同步：

```powershell
git checkout main
git pull origin main
```
