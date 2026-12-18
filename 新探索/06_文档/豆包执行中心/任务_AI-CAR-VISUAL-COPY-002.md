# AI-CAR-VISUAL-COPY-002：素材守卫修复与变异测试复验

## 任务状态
待豆包独立测试。代码由 ChatGPT 修改；豆包只负责测试、变异验证和报告。

## 目标分支
feat/ai-car-visual-copy-upgrade

## 测试范围
本轮 HEAD 应包含：
- visual_assets.py：权利白名单、路径边界、schema 类型、media_types 参数校验、public_domain 证明语义修复
- test_editorial_visual_assets.py：修复两项侥幸通过测试，并新增边界用例
- 视觉与文案规范：明确 manifest 本机专用及 asset_root 绝对路径语义

## 需要验证的修复
1. 未授权 rights：测试使用非空 rights_evidence，只让 rights 值不在白名单；断言异常信息含「权利状态未获批准」。
2. 路径穿越：在素材根目录外真实创建 outside.jpg；断言异常信息含「越出素材根目录」。
3. schema_version：布尔值 true 必须拒绝，不能因 Python 中 True == 1 而通过。
4. media_types：传入字符串 "image" 必须显式报错，不能静默返回空结果。
5. public_domain：允许 rights_evidence 为空字符串，但 source 仍必须填写。
6. 重新验证精确车型配置匹配、重复角色、SHA256、缺失文件等原有守卫。

## 豆包执行步骤
1. 遵循执行中心 README 的独立 worktree、安全和脱敏要求。
2. 在仓库外创建 detached worktree，检出最新 feat/ai-car-visual-copy-upgrade。
3. 把实际 HEAD SHA 写入报告；若分支在测试期间继续变化，停止并报告。
4. 运行：
   - python -m unittest 新探索/05_脚本/tests/test_editorial_visual_assets.py -v
   - python -m unittest discover -s 新探索/05_脚本/tests -v
   - python -m compileall -q 新探索/05_脚本/core/editorial/visual_assets.py 新探索/05_脚本/tests/test_editorial_visual_assets.py
5. 必须做定向变异测试，且只在仓库外复制的临时源码上操作：
   - 删除/禁用 rights 白名单判断，目标用例必须失败；
   - 删除/禁用路径 _inside 越界判断，目标用例必须失败；
   - 放宽 schema_version 类型判断，让 bool 通过，目标用例必须失败；
   - 移除 media_types 字符串拒绝逻辑，目标用例必须失败。
   变异源码不得覆盖 worktree 文件；记录每项变异是否被测试杀死。
6. 检查测试后 git status 干净，且未访问或写入生产素材、成片目录。
7. 只新增本任务报告文件，不得修改源代码、测试文件、规范或当前任务入口。
8. 报告路径：新探索/06_文档/本机测试报告/AI-CAR-VISUAL-COPY-002.md
9. 按既有方式推送报告；如 git 推送不可用，使用项目已验证的 GitHub API 备用方式，确保只新增报告。

## 禁止事项
- 不修改开发代码或测试代码；修复由 ChatGPT 负责。
- 不下载网络车型图片，不采集图片视频素材。
- 不运行 editorial_lab 真实生产、samples、--run、数据刷新或发布。
- 不覆盖009-R2评审素材，不启动010，不合并 main，不创建或合并 PR。
- 不提交本机 manifest、图片、视频、音频、个人绝对路径或凭据。

## 验收标准
- 新增和修改后的单测全部通过。
- 全量回归无新增失败。
- compileall 通过。
- 上述四项变异必须全部被测试杀死。
- 测试报告包含实际 HEAD、测试命令、总数、变异结果、污染检查和脱敏声明。
