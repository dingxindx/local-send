---
alwaysApply: true
scene: git_message
---

Git 提交信息生成规则（版本号强制版）

一、核心要求（最高优先级）
每次生成的 commit message 的第一行，必须以版本号开头。

格式：
<version> <type>(<scope>): <subject>

示例：
v1.2.3 feat(user): 增加用户积分功能
v2.0.0 fix(cart): 修复结算金额计算错误


二、版本号规则（语义化版本 2.0.0）

版本号格式：v<major>.<minor>.<patch>

版本号如何决定（按优先级从高到低）：
1. 用户明确指定 → 直接用用户给的版本号
2. 用户说"升级版本" → 根据变更类型自动升级
3. 当前仓库已有 tag → 取最新的 tag 版本号
4. 当前仓库无 tag → 从 v0.1.0 开始

自动升级规则（当变更类型明确时）：
- BREAKING CHANGE 或 ! → major +1，minor/patch 归零（如 v1.2.3 → v2.0.0）
- feat → minor +1，patch 归零（如 v1.2.3 → v1.3.0）
- fix 或 perf → patch +1（如 v1.2.3 → v1.2.4）
- 其他类型（docs/style/refactor/test/chore） → 版本号不变


三、提交信息完整格式

<version> <type>(<scope>): <subject>

[可选] <body>

[可选] <footer>

字段说明：
- version：版本号，v开头
- type：feat/fix/docs/style/refactor/perf/test/chore
- scope：影响范围，可选
- subject：简短描述，不超过72字符
- body：详细说明，可选
- footer：关联issue或BREAKING CHANGE，可选


四、典型场景示例

场景1：新增功能
v1.2.0 feat(order): 支持订单批量导出
- 增加导出按钮
- 支持CSV/Excel格式

场景2：修复Bug
v1.2.1 fix(payment): 修复微信支付回调验签失败
Closes #456

场景3：不兼容变更
v2.0.0 refactor(api)!: 重构用户接口，RESTful风格
BREAKING CHANGE: /user/info 变更为 /users/me

场景4：文档/配置变更（版本号不变）
v1.2.1 docs(readme): 更新部署说明


五、特殊情况处理

用户没说版本，仓库无tag → 使用 v0.1.0
用户说"保持当前版本" → 沿用上一次提交的版本号
多个commit合并为一个 → 取最高版本（按语义化版本比较）
无法判断变更类型 → 询问用户，默认保持版本号不变


六、AI 执行检查清单

生成 commit message 前，依次确认：
- 版本号是否存在？
- 版本号是否符合 v<major>.<minor>.<patch> 格式？
- 版本号是否正确（根据变更类型或用户指定）？
- type 是否正确？
- 第一行长度 ≤ 72 字符？

全部满足后再输出。