# Git Flow 完整流程（对接本仓库）

远程仓库：**https://github.com/yxx899/aisichu**  
本地项目：`C:\Users\杨晓旭\Desktop\杨晓旭`

按顺序看本目录文档，边看边在终端执行：

| 顺序 | 文件 | 内容 |
| --- | --- | --- |
| 1 | [01-初始化并关联远程仓库.md](./01-初始化并关联远程仓库.md) | `git init`、首次提交、推 `main` |
| 2 | [02-创建dev分支.md](./02-创建dev分支.md) | 从 main 创建并推送 `dev` |
| 3 | [03-功能分支开发与合并到dev.md](./03-功能分支开发与合并到dev.md) | `feature/*` 开发，手动 merge 到 `dev` |
| 4 | [04-dev提交PR合并到main.md](./04-dev提交PR合并到main.md) | `dev` → `main` 提 PR 并合并 |
| 5 | [05-常用命令速查.md](./05-常用命令速查.md) | 日常命令 + 口诀 |

## 试题对应关系

| 评分点 | 你要做的事 |
| --- | --- |
| 主分支、dev、功能分支 | 完成 01～03 |
| 主分支不可直接推，必须 PR | 完成 04 |
| 功能从 dev 切出，做完合并回 dev | 完成 03 |
| 全部做完后推 dev 并 PR 进 main | 完成 04 |

## 注意

- 不要提交 `.env`（含千问 Key）
- 录屏时把 `git checkout` / `git merge` / 创建 PR 的过程录进去
- 若 `git push` 要登录：可用 `gh auth login`，或改用 HTTPS 按网页提示操作
