# 2. 创建 dev 集成分支

试题要求：有 **main**、**dev**、**功能分支**。

```powershell
cd C:\Users\杨晓旭\Desktop\杨晓旭

# 确保在 main 上
git checkout main

# 从 main 拉出 dev
git checkout -b dev

# 推送到远程，并设置上游
git push -u origin dev
```

之后日常开发都在 `dev` / `feature/*` 上，**不要直接往 main 推业务代码**。
