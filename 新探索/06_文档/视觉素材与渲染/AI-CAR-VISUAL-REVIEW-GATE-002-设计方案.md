# AI-CAR-VISUAL-REVIEW-GATE-002：人工复核收据与分镜绑定门

## 目标
在只读技术预检通过之后，增加一层可审计的人工作业声明：将车型身份确认、权利范围确认绑定到当前 manifest 指纹、每张素材 SHA、车型/年款/配置/角色，以及拟审阅的主体和分镜。本任务不接入真实素材、不生成静态帧、不启动 FFmpeg、不执行视频渲染或发布。

## 为什么需要
INGEST-001 证明图片可读、SHA 可核对、路径和像素边界安全，但技术通过不代表照片一定是正确年款/配置，也不代表许可适用于项目用途。现有 rights 白名单和 rights_evidence 文本只能作为登记信息，不能自动构成授权证明。新的 gate 将人工确认作为显式、可复核的输入，并阻止清单或素材发生变化后沿用旧确认。

## 人工复核收据 v1
收据保存在仓库外。示意结构：

    {
      "schema_version": 1,
      "review_status": "approved",
      "reviewer": "人工审核人标识",
      "reviewed_at": "2026-12-19T10:00:00+08:00",
      "manifest_sha256": "<manifest 文件原始字节 SHA-256>",
      "request_sha256": "<subjects 与 shots 规范化 JSON 的 SHA-256>",
      "permitted_uses": ["pre_render_validation"],
      "assets": [{
        "asset_id": "稳定素材 ID",
        "sha256": "<素材 SHA-256>",
        "car": "完整车型名称",
        "year": "明确年款",
        "trim": "明确配置",
        "role": "exterior_front",
        "identity_confirmed": true,
        "rights_confirmed": true,
        "permitted_uses": ["pre_render_validation"]
      }]
    }

约束：
- 收据必须覆盖 manifest 中全部素材，不能缺少、重复或额外添加 asset_id。
- manifest SHA、分镜请求 SHA 与每张素材 SHA 必须逐一匹配；车型身份字段必须逐项相等。分镜请求 SHA 覆盖 subjects 与 shots 的规范化 JSON，任何镜头时长、顺序、主体或绑定变化都使旧收据失效。
- identity_confirmed 和 rights_confirmed 必须是 JSON 布尔值 true。
- reviewed_at 必须包含时区；重复 JSON 键拒绝。
- 当前只接受 pre_render_validation 用途。此标记只允许进入下一步独立设计/审批，不等于授权静态帧生成、视频渲染、商业发布。
- 收据是人工声明，不是数字签名，不证明审核人身份、证据材料真实性或法律许可有效性。

## 命令行入口

新增 tools/visual_review_preflight.py，接收 manifest、review 收据、subjects JSON 数组和 shots JSON 数组四个路径参数。退出码 0 表示 gate ready，3 表示复核/素材/分镜不满足，2 表示请求 JSON 输入错误。输出只包含审核摘要与问题代码。首次准备收据时，可将 review 参数指向一个尚不存在的仓库外路径运行一次；虽然退出码为 3，但输出中的 manifest_sha256、request_sha256 可用于填写人工收据。

## 输出
validate_visual_review(...) 返回不含本机路径的报告：ready、manifest SHA、素材/主体/镜头数量、问题代码、legal_authorization_verified=false、rendered=false、files_modified=false。任何问题均 fail closed。

## 本任务禁止
- 不下载、复制、移动、重命名或修改真实素材和 manifest。
- 不生成静态预览图/contact sheet，不运行 render_video 或 FFmpeg。
- 不执行 editorial_lab、数据刷新、生产写入、排期或发布。
- 不触碰 main、009-R2，不启动 010；不创建或合并 PR。
