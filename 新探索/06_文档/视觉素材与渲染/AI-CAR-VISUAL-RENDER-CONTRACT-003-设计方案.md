# AI-CAR-VISUAL-RENDER-CONTRACT-003：视频输出规格契约

## 目标
在素材技术预检和人工复核收据通过后，增加只读视频输出规格契约，检查画布尺寸、帧率、编码格式、音频采样率、最大时长和字幕安全区。

## 本任务不做什么
- 不生成静态帧、contact sheet、视频或音频。
- 不启动 FFmpeg，不调用 render_video。
- 不接入真实素材，不写入素材目录。
- 不把人工复核声明解释为法律授权。
- 不授权渲染或发布。

## Profile v1
- 竖屏：1080x1920、720x1280；横屏：1920x1080、1280x720。
- 帧率：24/25/30/50/60 fps（整数帧率）。
- 视频编码标识：h264、hevc；像素格式：yuv420p。
- 音频采样率：44100 或 48000 Hz。
- 最大时长：1000–600000 ms。
- safe_area 使用 top/bottom/left/right 百分比整数，单边 0–40%，水平和垂直保留区域必须大于 20%。

## API
validate_render_contract(review_report, storyboard, profile) 返回只读摘要和问题代码。
- review_report 必须 ready=true。
- legal_authorization_verified 必须始终 false。
- rendered、files_modified、render_authorized 必须始终 false。
- 分镜总时长不能超过 profile.max_duration_ms。
- 布尔值不得冒充整数。

## 后续边界
本任务通过只说明规格与分镜兼容。真实素材静态帧审阅、FFmpeg 渲染或发布，必须由后续独立任务明确授权。
